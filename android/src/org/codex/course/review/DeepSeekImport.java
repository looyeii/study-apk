package org.codex.course.review;

import android.app.Activity;
import android.webkit.WebView;
import java.io.*;
import java.net.*;
import java.util.concurrent.*;
import org.json.*;

/** DeepSeek native text and visual chat transport. */
final class DeepSeekImport {
    private static final String BASE="https://api.deepseek.com";
    private final Activity activity;
    private final WebView web;
    private final CloudImport owner;
    private final ExecutorService executor=Executors.newFixedThreadPool(3);
    private final java.util.Set<HttpURLConnection> active=ConcurrentHashMap.newKeySet();
    DeepSeekImport(Activity activity,WebView web,CloudImport owner){
        this.activity=activity;this.web=web;this.owner=owner;
    }
    private static final class ApiError extends IOException {
        final int code;
        ApiError(int code,String message){super(message);this.code=code;}
    }
    void close(){
        executor.shutdownNow();
        for(HttpURLConnection c:active){ try{c.disconnect();}catch(Exception ignored){} }
        active.clear();
    }
    interface Job { String run() throws Exception; }
    private void execute(String id,Job job){
        if(id==null||!id.matches("[0-9-]+"))return;
        executor.execute(()->{
            String result="",error="";
            try{result=job.run();}catch(Exception e){error=safe(e);}
            final String js="window.cloudReply&&window.cloudReply("+JSONObject.quote(id)+","+JSONObject.quote(result)+","+JSONObject.quote(error)+")";
            web.post(()->{if(!activity.isDestroyed())web.evaluateJavascript(js,null);});
        });
    }
    private static String safe(Exception e){
        String message=e.getMessage();
        if(message==null||message.trim().isEmpty())message=e.getClass().getSimpleName();
        // No credentials or raw request payload in the status display.
        message=message.replaceAll("sk-[A-Za-z0-9_-]+","[密钥]").replaceAll("data:[^\\s]+","[图片]").replaceAll("[\\r\\n]+"," ");
        return message.substring(0,Math.min(240,message.length()));
    }
    private static String errorMessage(JSONObject object){
        JSONObject error=object.optJSONObject("error");
        return error==null?"接口返回异常":error.optString("message","接口返回异常");
    }
    private HttpURLConnection connection(String path,String key,int timeout) throws IOException {
        HttpURLConnection c=(HttpURLConnection)new URL(BASE+path).openConnection();
        active.add(c);c.setInstanceFollowRedirects(false);c.setConnectTimeout(20000);c.setReadTimeout(timeout);
        c.setRequestProperty("Authorization","Bearer "+key);return c;
    }
    private JSONObject response(HttpURLConnection c,int max) throws Exception {
        int status=c.getResponseCode();
        InputStream raw=status>=200&&status<300?c.getInputStream():c.getErrorStream();
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        if(raw!=null)try(InputStream in=raw){
            byte[] buffer=new byte[16384];int n;
            while((n=in.read(buffer))!=-1){if(data.size()+n>max)throw new IOException("DeepSeek 返回内容超过接收限制");data.write(buffer,0,n);}
        }
        JSONObject object;
        try{object=new JSONObject(data.toString("UTF-8"));}catch(JSONException e){
            if(status<200||status>=300)throw new ApiError(status,"DeepSeek HTTP "+status);
            throw new IOException("DeepSeek 返回了不完整的 JSON");
        }
        if(status<200||status>=300)throw new ApiError(status,"DeepSeek HTTP "+status+" · "+errorMessage(object));
        if(object.has("error"))throw new IOException("DeepSeek · "+errorMessage(object));
        return object;
    }
    private JSONObject text(String value) throws JSONException {return new JSONObject().put("type","text").put("text",value);}
    private JSONObject image(String data) throws JSONException {
        if(data==null||!data.matches("(?s)data:image/(?:jpeg|png|gif|webp);base64,.+")||data.length()>36000000)throw new JSONException("不支持的图片格式或图片过大");
        return new JSONObject().put("type","image_url").put("image_url",new JSONObject().put("url",data).put("detail","original"));
    }
    void request(String id,String data,boolean visual,boolean thinking,String task,String rule){
        execute(id,()->{
            if(data==null||data.length()>42000000)throw new IOException("请求内容过大，请缩小范围");
            String key=owner.deepSeekKey();
            JSONArray content=new JSONArray();
            if("context".equals(task)||"vision-context".equals(task)||"word-repair".equals(task)||"vision-repair".equals(task)){
                JSONObject input=new JSONObject(data);
                String previous=input.optString("previous"),pending=input.optString("pending"),feedback=input.optString("feedback");
                if(!previous.isEmpty())content.put(text("上一段已识别内容，仅供章节与续题上下文，禁止重复输出："+previous));
                if(!pending.isEmpty()){
                    content.put(text("上一段末尾有未完题："+pending+"。若本段有续题，第一题必须包含该题全部已知内容及本段续文，并标 resumed=true。不得新增无依据正文。"));
                    String priorImage=input.optString("priorImage");
                    if(!priorImage.isEmpty())content.put(text("上一段未完题的原图，仅供合并续题。")).put(image(priorImage));
                }
                if(!feedback.isEmpty())content.put(text("本段上次返回存在以下结构错误，请重新阅读本次原始材料纠正，每个字段独立输出："+feedback));
                if("word-repair".equals(task)||"vision-repair".equals(task)){
                    JSONArray reference=input.optJSONArray("localReference"),targets=input.optJSONArray("targets");
                    if(reference!=null)content.put(text("本段本地分题模型参考结果（可能有错，必须与原文核对；原文重复选项请保留）："+reference));
                    if(targets!=null&&targets.length()>0){
                        content.put(text("只修正以下失败题，已经通过的题不要重复输出。每个修正题必须带原 repairId；仍以 questions 数组返回，answers 可为空。不得改变原题号："+targets));
                    }else content.put(text("本段整体结构不完整，请重新输出全部题目与答案表。"));
                }
                content.put(text(input.optBoolean("last")?"这是最终分段，所有本段题目应完整；确有原文缺失时明确标注。":"只识别本段材料；如末题确实跨段，标 incomplete=true。"));
                if("vision-context".equals(task)||"vision-repair".equals(task))content.put(text("当前分段原始高清图片：")).put(image(input.getString("source")));
                else content.put(text("当前分段原始文字：\n"+input.getString("source")));
            }else if("explain".equals(task)){
                JSONObject input=new JSONObject(data);
                content.put(text(new JSONObject().put("questions",input.getJSONArray("questions")).toString()));
                JSONArray images=input.optJSONArray("images");
                if(images!=null)for(int i=0;i<images.length();i++){
                    JSONObject entry=images.getJSONObject(i);content.put(text("题目关联图片 "+entry.getString("ref"))).put(image(entry.getString("data")));
                }
            }else if(visual){content.put(text("逐行转录试题图。")).put(image(data));}
            else content.put(text(data));
            return chat(key,content,thinking,rule,"explain".equals(task));
        });
    }
    private String chat(String key,JSONArray content,boolean thinking,String rule,boolean explanation) throws Exception {
        int limit=explanation?(thinking?32768:16384):(thinking?65536:32768);
        JSONObject body=new JSONObject().put("model","deepseek-flash").put("stream",false).put("max_tokens",limit)
            .put("thinking",new JSONObject().put("type",thinking?"enabled":"disabled"))
            .put("response_format",new JSONObject().put("type","json_object"))
            .put("messages",new JSONArray().put(new JSONObject().put("role","system").put("content",rule))
                .put(new JSONObject().put("role","user").put("content",content)));
        for(int attempt=0;;attempt++){
            HttpURLConnection c=connection("/chat/completions",key,thinking?420000:240000);
            try{
                c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");
                byte[] bytes=body.toString().getBytes("UTF-8");
                if(bytes.length>48*1024*1024)throw new IOException("请求超过 DeepSeek 请求体限制");
                c.setFixedLengthStreamingMode(bytes.length);
                try(OutputStream out=c.getOutputStream()){out.write(bytes);}
                JSONObject choice=response(c,12*1024*1024).getJSONArray("choices").getJSONObject(0);
                String finish=choice.optString("finish_reason");
                String value=choice.getJSONObject("message").optString("content","").trim();
                if("length".equals(finish))throw new IOException("DeepSeek 输出被截断 (length)，请缩小识别范围");
                if(!"stop".equals(finish))throw new IOException("DeepSeek 生成结束状态："+finish);
                if(value.isEmpty()||"null".equals(value))throw new IOException("DeepSeek 返回空 JSON");
                try{new JSONObject(value);}catch(JSONException e){throw new IOException("DeepSeek 返回的 JSON 无法解析");}
                return value;
            }catch(ApiError e){
                if(attempt>=1||!(e.code==429||e.code==500||e.code==502||e.code==503||e.code==504))throw e;
                Thread.sleep(1800);
            }finally{active.remove(c);c.disconnect();}
        }
    }
}
