package org.codex.course.review;

import android.app.Activity;
import android.app.ActivityManager;
import android.os.Build;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import org.json.JSONObject;

final class OfflineAI {
    private static final long[] LENGTH={1280835840L,2740937888L,668227264L,672423616L};
    private static final String[] SHA={
        "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223",
        "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4",
        "7035e9cb8d7c6a9681d07eef9a364783e86ea4cd73faab2eabb4f43a101830c7",
        "cd88edcf8d031894960bb0c9c5b9b7e1fea6ebee02b9f7ce925a00d12891f864"};
    private static final String[] REV={"f6d5376be1edb4d416d56da11e5397a961aca8ae","e87f176479d0855a907a41277aca2f8ee7a09523"};
    private final WebView web;
    private final Activity host;
    private final File dir;
    private final ExecutorService exec=Executors.newSingleThreadExecutor();
    private volatile String status="";
    private volatile int fetching=-1;
    private volatile boolean closed,stop,busy;
    private volatile int resident=-1;
    private volatile boolean pinned;
    private volatile String engineStatus="";
    private boolean loaded;
    private static native byte[] generate(String path,byte[] data,String projection,byte[] image,int width,int height);
    private static native void release();
    private static native byte[] generateGpu(String path,byte[] data,String projection,byte[] image,int width,int height);
    private static native void releaseGpu();
    private volatile boolean gpu, gpuFailed;
    private boolean gpuLoaded;
    @JavascriptInterface public synchronized void enableGpu(boolean on){
        if(!busy&&!pinned&&!closed){
            gpu=on&&!gpuFailed&&"arm64-v8a".equals(Build.SUPPORTED_ABIS[0]);
        }
    }
    private byte[] infer(String path,byte[] data,String projection,byte[] image,int width,int height){
        if(gpu){
            try{
                if(!gpuLoaded){
                    System.loadLibrary("course_opencl");
                    gpuLoaded=true;
                }
                byte[] result=generateGpu(path,data,projection,image,width,height);
                if(result!=null)return result;
            }catch(LinkageError unavailable){
                gpuLoaded=false;
            }
            if(gpuLoaded)releaseGpu();
            gpuFailed=true;
            gpu=false;
        }
        return generate(path,data,projection,image,width,height);
    }
    OfflineAI(Activity a, WebView w){
        host=a; web=w; dir=new File(a.getNoBackupFilesDir(),"offline-qwen");
        dir.mkdirs(); w.addJavascriptInterface(this,"LocalQwen");
    }
    private File model(int k,boolean part){return new File(dir,"q35-"+(2+2*(k%2))+(k<2?"-q4km":"-vision-f16")+(part?".part":".gguf"));}
    private boolean valid(int k){return k>=0&&k<LENGTH.length;}
    private boolean supported(){return android.os.Process.is64Bit() && (Build.SUPPORTED_ABIS[0].equals("arm64-v8a")||Build.SUPPORTED_ABIS[0].equals("x86_64"));}
    private boolean ready(int k){return model(k,false).length()==LENGTH[k];}
    @JavascriptInterface public String info(int k){
        if(!valid(k))return "{}";
        try{return new JSONObject().put("ok",supported()).put("ready",ready(k))
          .put("gpuOption","arm64-v8a".equals(Build.SUPPORTED_ABIS[0])).put("gpu",gpu).put("gpuFailed",gpuFailed)
          .put("bytes",model(k,true).length()).put("size",LENGTH[k]).put("fetch",fetching)
          .put("resident",resident).put("pinned",pinned).put("engineStatus",engineStatus).put("message",status).put("busy",busy).toString();}catch(Exception e){return "{}";}
    }
    @JavascriptInterface public synchronized void download(int k){
        if(closed||!valid(k)||!supported()||ready(k)||fetching>=0||busy)return;
        stop=false;status="准备下载";fetching=k;
        exec.execute(()->{
            try{fetch(k);status="模型已校验，可离线使用";}
            catch(Exception e){status=stop?"已暂停，可续传":e.getMessage()!=null&&e.getMessage().startsWith("模型")?e.getMessage():"下载中断，请检查网络后继续";}
            finally{fetching=-1;}
        });
    }
    @JavascriptInterface public void pause(){stop=true;}
    private void check() throws IOException{if(stop||closed)throw new InterruptedIOException();}
    private void fetch(int k)throws Exception{
        File part=model(k,true);
        if(part.length()>LENGTH[k]&&!part.delete())throw new IOException("模型文件无法清理");
        if(dir.getUsableSpace()<LENGTH[k]-part.length()+150000000L)throw new IOException("模型存储空间不足");
        String name="Qwen3.5-"+(2+2*(k%2))+"B";
        String repo="/unsloth/"+name+"-GGUF/resolve/";
        String[] src={"https://modelscope.cn"+repo+"master/","https://huggingface.co"+repo+REV[k%2]+"/"};
        byte[] buf=new byte[131072];
        int fails=0,tries=0;
        while(part.length()<LENGTH[k]){
            check();long start=part.length();
            status="下载中";
            HttpURLConnection c=null;
            try{
                URL url=new URL(src[tries++%2]+(k<2?name+"-Q4_K_M.gguf":"mmproj-F16.gguf"));
                for(int j=0;j<8;j++){
                    if(!"https".equals(url.getProtocol()))throw new IOException();
                    c=(HttpURLConnection)url.openConnection();
                    c.setConnectTimeout(12000);c.setReadTimeout(20000);c.setInstanceFollowRedirects(false);
                    c.setRequestProperty("Accept-Encoding","identity");
                    if(start>0)c.setRequestProperty("Range","bytes="+start+"-");
                    int code=c.getResponseCode();
                    if(code>=300&&code<400){
                        url=new URL(url,c.getHeaderField("Location"));c.disconnect();c=null;continue;
                    }
                    String r=c.getHeaderField("Content-Range");
                    if(code!=200&&code!=206||code==206&&(r==null||!r.startsWith("bytes "+start+"-")))throw new IOException();
                    try(InputStream in=c.getInputStream();FileOutputStream out=new FileOutputStream(part,code==206&&start>0)){
                        long offset=code==206?start:0;
                        int n;
                        while((n=in.read(buf))!=-1){
                            check();offset+=n;if(offset>LENGTH[k])throw new IOException();
                            out.write(buf,0,n);
                        }
                        out.getFD().sync();
                    }
                    break;
                }
                if(part.length()<=start)throw new IOException();
                fails=0;
            }catch(IOException e){
                check();if(part.length()>start)fails=0;
                if(++fails>=5)throw e;
                status="正在重连";Thread.sleep(1000);
            }finally{if(c!=null)c.disconnect();}
        }
        status="正在校验 SHA-256";
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        try(InputStream in=new FileInputStream(part)){
            int n;while((n=in.read(buf))!=-1){check();digest.update(buf,0,n);}
        }
        StringBuilder hex=new StringBuilder();
        for(byte b:digest.digest())hex.append(Integer.toHexString((b&255)+256).substring(1));
        if(!hex.toString().equals(SHA[k])){
            part.delete();throw new IOException("模型校验失败，请重新下载");
        }
        check();if(!part.renameTo(model(k,false)))throw new IOException("模型保存失败");
    }
    @JavascriptInterface public synchronized void remove(int k){
        if(!valid(k)||busy||fetching>=0||closed)return;
        if(resident>=0 && resident%2==k%2){status="请先关闭模型";return;}
        model(k,true).delete();model(k,false).delete();
        status=model(k,true).exists()||model(k,false).exists()?"删除失败":"已删除";
    }
    // All JNI calls share one serial executor. A warm-up uses synthetic data only.
    private void prepare(int k,boolean image) throws IOException {
        int target=k+(image?2:0);
        if(resident!=target)unload();
        ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();
        ((ActivityManager)host.getSystemService(Activity.ACTIVITY_SERVICE)).getMemoryInfo(m);
        if(m.lowMemory||(!loaded&&m.availMem<LENGTH[k]+(image?LENGTH[k+2]+700000000L:300000000L)))throw new IOException();
        if(!loaded){System.loadLibrary("course_qwen");loaded=true;}
    }
    @JavascriptInterface public synchronized void startModel(int k,boolean image){
        if(closed||busy||fetching>=0||!supported()||k<0||k>1||!ready(k)||(image&&!ready(k+2)))return;
        busy=true;engineStatus="正在加载模型…";
        exec.execute(()->{
            try{
                prepare(k,image);
                String prompt=image?"只回复数字1":"<|im_start|>user\n只回复数字1<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";
                byte[] out=infer(model(k,false).getAbsolutePath(),prompt.getBytes(StandardCharsets.UTF_8),
                    image?model(k+2,false).getAbsolutePath():null,image?new byte[64*64*3]:null,64,64);
                if(out==null)throw new IllegalStateException();
                resident=k+(image?2:0);pinned=true;engineStatus="";
            }catch(Throwable e){unload();engineStatus=e instanceof IOException?"可用内存不足，未能开启模型":"模型加载失败，请检查组件";}
            finally{busy=false;}
        });
    }
    @JavascriptInterface public synchronized void stopModel(){
        if(closed||busy||resident<0)return;
        busy=true;engineStatus="正在关闭模型…";
        exec.execute(()->{try{unload();engineStatus="模型已关闭";}finally{busy=false;}});
    }
    private static final String PROMPT_PLAIN="请按从上到下、从左到右的顺序，逐行原样转录图片中真实可见的试题文字。保留题号、选项字母、上下标和公式。题干和各选项分别换行，横排或双栏选项按原字母分开，每项写为字母、句点和原文，缺项不补不改号。只输出图片中真实印出的文字，图片中没有的文字一律不要输出，严禁猜测或补写答案。跳过原文解析、解题步骤和导航栏。不要将跨行选项拆成新题。不回答问题，不推理，不添加说明或 Markdown。";
    private static final String PROMPT_COLOR="请按从上到下、从左到右的顺序逐行转录图片中可见的试题文字。保留题号、选项字母、原有答案、上下标和公式。题干和各选项分别换行。横排或双栏选项按原字母分开，每项写为字母、句点和原文，缺项不补不改号。若某选项有红字、高亮底色、打勾或画圈标记，保持选项原文不变，并在该题末尾单独写一行“答案：X”；无标记则不要写任何答案行，严禁猜测答案。跳过原文解析、解题步骤和导航栏。不要将跨行选项拆成新题。不回答问题，不补写，不推理，不添加说明或 Markdown。";
    @JavascriptInterface public void run(int k,String id,String prompt){submit(k,id,prompt,null,0,0);}
    @JavascriptInterface public void readImage(int k,String id,String image,int width,int height){
        readImageColored(k,id,image,width,height,false);
    }
    @JavascriptInterface public void readImageColored(int k,String id,String image,int width,int height,boolean colored){
        if(image==null||image.length()>4200000||width<1||width>1024||height<1||height>1024)return;
        submit(k,id,colored?PROMPT_COLOR:PROMPT_PLAIN,image,width,height);
    }
    private synchronized void submit(int k,String id,String prompt,String image,int width,int height){
        if(closed||id==null||!id.matches("[0-9-]{1,90}"))return;
        if(!valid(k)||k>1||!ready(k)||(image!=null&&!ready(k+2))||busy||fetching>=0||prompt==null||prompt.length()>4000){reply(id,"","模型不可用或任务进行中");return;}
        busy=true;
        exec.execute(()->{
            String result="",error="";
            try{
                prepare(k,image!=null);
                byte[] rgb=image==null?null:android.util.Base64.decode(image,android.util.Base64.DEFAULT);
                byte[] out=infer(model(k,false).getAbsolutePath(),prompt.getBytes(StandardCharsets.UTF_8),
                        image==null?null:model(k+2,false).getAbsolutePath(),rgb,width,height);
                if(out==null)throw new IllegalStateException();
                resident=k+(image==null?0:2);
                result=new String(out,StandardCharsets.UTF_8);
            }catch(IOException e){error="可用内存不足，请关闭其他应用或选用较小模型";}
            catch(Throwable t){error="本机无法运行此模型";}
            finally{if(!error.isEmpty())unload();busy=false;reply(id,result,error);}
        });
    }
    private void reply(String id,String text,String error){
        if(!closed)web.post(()->{if(!closed)web.evaluateJavascript("window.qwenReply&&window.qwenReply("+JSONObject.quote(id)+","+JSONObject.quote(text)+","+JSONObject.quote(error)+")",null);});
    }
    private void unload(){
        resident=-1;
        pinned=false;
        if(gpuLoaded)releaseGpu();
        if(loaded){release();loaded=false;}
    }
    @JavascriptInterface public synchronized void finish(){if(!closed)exec.execute(()->{if(!pinned)unload();});}
    synchronized void close(){closed=true;stop=true;exec.execute(this::unload);exec.shutdown();}
}
