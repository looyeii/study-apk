package org.codex.course.review;

import android.app.Activity;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.webkit.*;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Private, off-screen access to the same WorkBuddy account as the account dialog. */
final class PocketSync {
    private static final String ORIGIN="https://course-pocket-30306.app.workbuddy.host";
    private static final String ADDRESS=ORIGIN+"/?sharecode=FUFA6J3P4A&deviceSync=1&syncV=2";
    private static final int LIMIT=17*1024*1024;
    private final Activity activity;
    private final PocketWindow accountWindow;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final List<WebView> clients=new ArrayList<>();
    private WebView background;
    private boolean loaded, closed;
    private boolean popupOpen;
    private Runnable pendingPopup;
    private String token,action,raw;
    private WebView recipient;
    private int responseLength;

    PocketSync(Activity activity, PocketWindow accountWindow){
        this.activity=activity;
        this.accountWindow=accountWindow;
        accountWindow.accountClosed=this::refresh;
        accountWindow.openGate=this::queuePopup;
    }
    void attach(WebView owner){
        clients.add(owner);
        owner.addJavascriptInterface(new Host(owner),"CourseSyncHost");
    }
    private static boolean isLocal(WebView owner){
        Uri url=Uri.parse(String.valueOf(owner.getUrl()));
        return "https".equals(url.getScheme())&&"appassets.androidplatform.net".equals(url.getAuthority());
    }
    private static boolean trusted(String value){
        if(value==null)return false;
        Uri url=Uri.parse(value);
        return "https".equals(url.getScheme())&&"course-pocket-30306.app.workbuddy.host".equals(url.getAuthority());
    }
    private final class Host {
        private final WebView owner;
        private String sending="", operation="";
        private StringBuilder parts=new StringBuilder();
        Host(WebView owner){this.owner=owner;}
        @JavascriptInterface public void account(){
            activity.runOnUiThread(()->{if(!closed&&isLocal(owner))accountWindow.openAccount();});
        }
        @JavascriptInterface public void send(String id,String op,String chunk,boolean last){
            if(id==null||!id.matches("[A-Za-z0-9-]{1,80}")||!Arrays.asList("status","manifest","get","put","progress").contains(op)||chunk==null||chunk.length()>65536)return;
            activity.runOnUiThread(()->{
                if(closed||!isLocal(owner))return;
                if(!id.equals(sending)){sending=id;operation=op;parts=new StringBuilder();}
                if(!op.equals(operation))return;
                if(parts.length()+chunk.length()>LIMIT){parts=new StringBuilder();sending="";failure(owner,id,"error","单个题库超过同步大小限制");return;}
                parts.append(chunk);
                if(last){
                    String value=parts.toString();parts=new StringBuilder();sending="";
                    if(value.getBytes(StandardCharsets.UTF_8).length>LIMIT){failure(owner,id,"error","单个题库超过同步大小限制");return;}
                    start(owner,id,op,value);
                }
            });
        }
    }
    private void reply(WebView owner,String id,String part,boolean done){
        if(!closed&&isLocal(owner))owner.evaluateJavascript("window.courseSyncReceive&&window.courseSyncReceive("+JSONObject.quote(id)+","+JSONObject.quote(part)+","+done+")",null);
    }
    private void failure(WebView owner,String id,String code,String message){
        try{reply(owner,id,new JSONObject().put("ok",false).put("code",code).put("message",message).toString(),true);}catch(Exception ignored){}
    }
    private void clear(){token=null;recipient=null;action=null;raw=null;responseLength=0;if(pendingPopup!=null&&!closed)handler.post(this::beginPopup);}
    private void queuePopup(Runnable action){
        if(closed||popupOpen||pendingPopup!=null)return;
        pendingPopup=action;
        if(token==null)beginPopup();
    }
    private void beginPopup(){
        if(closed||token!=null||pendingPopup==null)return;
        Runnable action=pendingPopup;pendingPopup=null;
        // Allow the current SDK request to finish before a second WebView uses the same session.
        disposeBackground();CookieManager.getInstance().flush();popupOpen=true;
        try{action.run();}finally{if(!accountWindow.isShowing())popupOpen=false;}
    }
    private void disposeBackground(){
        loaded=false;
        if(background!=null){WebView old=background;background=null;old.stopLoading();old.destroy();}
    }
    private void failActive(String message){
        if(token!=null){failure(recipient,token,"network",message);clear();}
        disposeBackground();
    }
    private void start(WebView owner,String id,String op,String value){
        if(token!=null||popupOpen||pendingPopup!=null){failure(owner,id,"busy","账号窗口或同步任务正在使用云端会话，请稍后重试");return;}
        token=id;action=op;raw=value;recipient=owner;responseLength=0;
        handler.postDelayed(()->{if(id.equals(token))failActive("云题库连接超时，稍后重试");},70000);
        if(background==null)createBackground();else if(loaded)execute();
    }
    private void createBackground(){
        WebView view=background=new WebView(activity);
        WebSettings settings=view.getSettings();settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);
        settings.setAllowContentAccess(false);settings.setAllowFileAccess(false);settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);settings.setSupportMultipleWindows(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(view,false);
        view.setWebViewClient(new WebViewClient(){
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest request){
                WebResourceResponse sdk=CloudSdkFallback.intercept(activity,request);
                return sdk!=null?sdk:super.shouldInterceptRequest(w,request);
            }
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest request){return !trusted(request.getUrl().toString());}
            @Override public void onPageFinished(WebView w,String url){if(w==background&&trusted(url)&&trusted(w.getUrl())){loaded=true;execute();}}
            @Override public void onReceivedError(WebView w,WebResourceRequest request,WebResourceError error){if(w==background&&request.isForMainFrame())failActive("暂时无法连接云题库");}
        });
        view.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onJsPrompt(WebView w,String url,String msg,String value,JsPromptResult result){
                if(w!=background||!trusted(url)||!trusted(w.getUrl())||token==null||!(msg.equals("course-sync:"+token+":part")||msg.equals("course-sync:"+token+":done"))){result.cancel();return true;}
                boolean done=msg.endsWith(":done");String part=value==null?"":value;
                responseLength+=part.length();
                if(part.length()>65536||responseLength>LIMIT){result.cancel();failActive("云端同步数据超过大小限制");return true;}
                result.confirm("ok");reply(recipient,token,part,done);
                if(done){
                    boolean stale=part.contains("未知 action")||part.contains("\"code\":\"unavailable\"");
                    clear();
                    if(stale)disposeBackground();
                }
                return true;
            }
        });
        view.loadUrl(ADDRESS+"&_t="+System.currentTimeMillis());
    }
    private void execute(){
        WebView view=background;String id=token;
        if(view==null||id==null||!trusted(view.getUrl())||raw==null)return;
        String operation=action, value=raw;raw=null;
        view.evaluateJavascript("window.__courseSyncInput=''",null);
        for(int start=0;start<value.length();){
            int end=Math.min(start+65536,value.length());
            if(end<value.length()&&Character.isHighSurrogate(value.charAt(end-1)))end--;
            view.evaluateJavascript("window.__courseSyncInput+="+JSONObject.quote(value.substring(start,end))+";true",null);start=end;
        }
        String script="(async()=>{let result;try{if(location.origin!=="+JSONObject.quote(ORIGIN)+"||typeof window.CoursePocketWeb?.sync!=='function')result={ok:false,code:'unavailable',message:'云端同步服务尚未就绪'};else result=await window.CoursePocketWeb.sync("+JSONObject.quote(operation)+",JSON.parse(window.__courseSyncInput));}catch(e){result={ok:false,code:'error',message:'云端同步失败'}}finally{delete window.__courseSyncInput}let value;try{value=JSON.stringify(result)}catch(e){value='{}'}const prefix="+JSONObject.quote("course-sync:"+id+":")+";for(let start=0;start<value.length;){let end=Math.min(start+65536,value.length);if(end<value.length&&/[\\uD800-\\uDBFF]/.test(value[end-1]))end--;if(window.prompt(prefix+(end===value.length?'done':'part'),value.slice(start,end))!=='ok')break;start=end}})();true";
        view.evaluateJavascript(script,null);
    }
    void refresh(boolean account){
        if(closed)return;
        popupOpen=false;
        if(token!=null)failActive("账号状态已变化，请重新同步");else disposeBackground();
        for(WebView owner:clients)if(isLocal(owner))owner.evaluateJavascript("window.dispatchEvent(new CustomEvent('course-sync-refresh',{detail:"+account+"}))",null);
    }
    void close(){closed=true;pendingPopup=null;popupOpen=false;clear();handler.removeCallbacksAndMessages(null);disposeBackground();clients.clear();}
}
