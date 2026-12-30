#include <jni.h>
#include <llama.h>
#include <mtmd.h>
#include <mtmd-helper.h>
#include <algorithm>
#include <mutex>
#include <memory>
#include <string>
#include <vector>
#include <thread>
#ifdef COURSE_OPENCL
#define Java_org_codex_course_review_OfflineAI_release Java_org_codex_course_review_OfflineAI_releaseGpu
#define Java_org_codex_course_review_OfflineAI_generate Java_org_codex_course_review_OfflineAI_generateGpu
#endif

// One serialized model per process. JNI transfers UTF-8 bytes, including supplementary characters.
static std::mutex lockModel;
static llama_model * model=nullptr;
static llama_context * ctx=nullptr;
static std::string loaded;
static mtmd_context * vision=nullptr;
static std::once_flag backend;
static std::vector<llama_token> prefix;
static std::vector<uint8_t> snapshot;
static void clear_model(){
    prefix.clear();
    std::vector<uint8_t>().swap(snapshot);
    if(vision){mtmd_free(vision);vision=nullptr;}
    if(ctx) llama_free(ctx);
    if(model) llama_model_free(model);
    ctx=nullptr; model=nullptr; loaded.clear();
}
extern "C" JNIEXPORT void JNICALL Java_org_codex_course_review_OfflineAI_release(JNIEnv*,jclass){
    std::lock_guard<std::mutex> l(lockModel);
    clear_model();
}
extern "C" JNIEXPORT jbyteArray JNICALL Java_org_codex_course_review_OfflineAI_generate(JNIEnv *e,jclass,jstring file,jbyteArray prompt,jstring projection,jbyteArray rgb,jint width,jint height){
    std::lock_guard<std::mutex> l(lockModel);
    try {
        std::call_once(backend,[]{llama_backend_init();});
        const char *raw=e->GetStringUTFChars(file,nullptr);
        if(!raw)return nullptr;
        std::string path(raw);
        e->ReleaseStringUTFChars(file,raw);
        if(loaded!=path||!ctx||bool(rgb)!=bool(vision)){
            clear_model();
            auto mp=llama_model_default_params();
            mp.n_gpu_layers=0; mp.load_mode=LLAMA_LOAD_MODE_MMAP;
#ifdef COURSE_OPENCL
            if(!llama_supports_gpu_offload())return nullptr;
            mp.n_gpu_layers=99;
#endif
            model=llama_model_load_from_file(path.c_str(),mp);
            if(!model)return nullptr;
            auto cp=llama_context_default_params();
            cp.n_ctx=rgb?2048:1536; cp.n_batch=256; cp.n_ubatch=128;cp.n_seq_max=1;
            cp.n_threads=cp.n_threads_batch=std::max(1,std::min(4,(int)std::thread::hardware_concurrency()));
            ctx=llama_init_from_model(model,cp);
            if(!ctx){clear_model();return nullptr;}
            if(rgb){
                if(!projection){clear_model();return nullptr;}
                const char *proj=e->GetStringUTFChars(projection,nullptr);
                if(!proj){clear_model();return nullptr;}
                std::string enc(proj);e->ReleaseStringUTFChars(projection,proj);
                auto vp=mtmd_context_params_default();
                vp.use_gpu=false;vp.n_threads=cp.n_threads;vp.warmup=false;
                vp.image_max_tokens=768;
                vision=mtmd_init_from_file(enc.c_str(),model,vp);
                if(!vision){clear_model();return nullptr;}
            }
            loaded=path;
        }
        llama_memory_clear(llama_get_memory(ctx),false);
        const auto vocab=llama_model_get_vocab(model);
        const int n=e->GetArrayLength(prompt);
        if(n<=0||n>8192)return nullptr;
        std::string text(n,' ');
        e->GetByteArrayRegion(prompt,0,n,reinterpret_cast<jbyte*>(text.data()));
        if(rgb){
            if(width<1||height<1||width>1024||height>1024||e->GetArrayLength(rgb)!=width*height*3)return nullptr;
            std::vector<unsigned char> data(width*height*3);
            e->GetByteArrayRegion(rgb,0,data.size(),reinterpret_cast<jbyte*>(data.data()));
            std::unique_ptr<mtmd_bitmap,decltype(&mtmd_bitmap_free)> img(mtmd_bitmap_init(width,height,data.data()),mtmd_bitmap_free);
            std::unique_ptr<mtmd_input_chunks,decltype(&mtmd_input_chunks_free)> chunks(mtmd_input_chunks_init(),mtmd_input_chunks_free);
            if(!img||!chunks)return nullptr;
            text=std::string("<|im_start|>user\n")+mtmd_default_marker()+"\n"+text+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";
            mtmd_input_text input{text.c_str(),text.size(),false,true};
            const mtmd_bitmap * images[]={img.get()};
            if(mtmd_tokenize(vision,chunks.get(),&input,images,1))return nullptr;
            llama_pos pos=0;
            if(mtmd_helper_eval_chunks(vision,ctx,chunks.get(),0,0,256,true,&pos)||pos>1024)return nullptr;
        }else{
            std::vector<llama_token> ids(1376);
            int len=llama_tokenize(vocab,text.data(),n,ids.data(),ids.size(),false,true);
            if(len<=0)return nullptr;
            // Hybrid recurrent models need the full sequence state, including recurrent layers.
            int offset=0;
            if(!prefix.empty() && prefix.size() < size_t(len) &&
               std::equal(prefix.begin(),prefix.end(),ids.begin())){
                if(llama_state_seq_set_data(ctx,snapshot.data(),snapshot.size(),0)==snapshot.size()){
                    offset=int(prefix.size());
                }else{
                    llama_memory_clear(llama_get_memory(ctx),true);
                    prefix.clear();
                }
            }
            const auto boundary=text.rfind("<|im_start|>user\n");
            if(!offset && boundary!=std::string::npos && boundary>0){
                std::vector<llama_token> common(len);
                int count=llama_tokenize(vocab,text.data(),int(boundary),common.data(),len,false,true);
                if(count>0 && count<=256 && count<len && std::equal(common.begin(),common.begin()+count,ids.begin())){
                    if(llama_decode(ctx,llama_batch_get_one(ids.data(),count)))return nullptr;
                    offset=count;
                    prefix.clear();
                    size_t size=llama_state_seq_get_size(ctx,0);
                    if(size && size<=64*1024*1024){
                        snapshot.resize(size);
                        if(llama_state_seq_get_data(ctx,snapshot.data(),size,0)==size)
                            prefix.assign(ids.begin(),ids.begin()+count);
                    }
                }
            }
            for(int i=offset;i<len;i+=256){
                if(llama_decode(ctx,llama_batch_get_one(ids.data()+i,std::min(256,len-i))))return nullptr;
            }
        }
        auto chain_params=llama_sampler_chain_default_params();
        std::unique_ptr<llama_sampler,decltype(&llama_sampler_free)> sampler(llama_sampler_chain_init(chain_params),llama_sampler_free);
        llama_sampler_chain_add(sampler.get(),llama_sampler_init_penalties(128,1.07f,0.0f,0.0f));
        llama_sampler_chain_add(sampler.get(),llama_sampler_init_greedy());
        std::string answer;
        const int max_tokens=rgb?1024:512;
        for(int i=0;i<max_tokens;i++){
            auto token=llama_sampler_sample(sampler.get(),ctx,-1);
            llama_sampler_accept(sampler.get(),token);
            if(llama_vocab_is_eog(vocab,token))break;
            char piece[1024];
            int size=llama_token_to_piece(vocab,token,piece,sizeof(piece),0,false);
            if(size<0)return nullptr;
            answer.append(piece,size);
            if(llama_decode(ctx,llama_batch_get_one(&token,1)))return nullptr;
        }
        auto result=e->NewByteArray(answer.size());
        if(result)e->SetByteArrayRegion(result,0,answer.size(),reinterpret_cast<const jbyte*>(answer.data()));
        return result;
    } catch(...){clear_model();return nullptr;}
}
