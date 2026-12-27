package org.codex.course.review;

import android.app.Activity;
import android.app.Dialog;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.*;
import org.json.JSONObject;
import org.json.JSONTokener;
import java.nio.charset.StandardCharsets;

final class PocketWindow {
    private static final String ADDRESS="https://course-pocket-30306.app.workbuddy.host/?sharecode=FUFA6J3P4A&syncV=2";
    private static final String HOST="course-pocket-30306.app.workbuddy.host";
    private final Activity activity;
    private final WebView owner;
    private Dialog dialog;
    private WebView cloud;
    private String payload="", meta="null";
    private boolean busy,accountMode;
    java.util.function.Consumer<Boolean> accountClosed;
    java.util.function.Consumer<Runnable> openGate;

    PocketWindow(Activity activity,WebView owner){
        this.activity=activity;
        this.owner=owner;
        // No Java interface is attached to the remote WebView.
        owner.addJavascriptInterface(this,"CoursePocket");
    }
    private boolean local(){
        Uri u=Uri.parse(String.valueOf(owner.getUrl()));
        return "https".equals(u.getScheme()) && "appassets.androidplatform.net".equals(u.getAuthority()) &&
          ("/bank.html".equals(u.getPath())||"/local.html".equals(u.getPath()));
    }
    void openAccount(){
        if(activity.isFinishing()||activity.isDestroyed()||dialog!=null)return;
        Runnable action=()->{
            if(activity.isFinishing()||activity.isDestroyed()||dialog!=null)return;
            accountMode=true;payload="";meta="null";
            try{show();}catch(Exception e){close();message("无法连接账号服务，请稍后重试");}
        };
        if(openGate!=null)openGate.accept(action);else action.run();
    }
    boolean isShowing(){return dialog!=null;}
    private boolean trusted(String url){
        if(url==null)return false;
        Uri u=Uri.parse(url);
        return "https".equals(u.getScheme())&&HOST.equals(u.getAuthority());
    }
    @JavascriptInterface public void open(String raw){
        if(raw==null||raw.getBytes(StandardCharsets.UTF_8).length>2097152)return;
        activity.runOnUiThread(()->{
            if(!local()||activity.isFinishing()||activity.isDestroyed()||dialog!=null)return;
            Runnable action=()->{if(!local()||activity.isFinishing()||activity.isDestroyed()||dialog!=null)return;try{
                accountMode=false;
                meta="null";
                if(!raw.isEmpty()){
                    JSONObject b=new JSONObject(raw);
                    meta=new JSONObject().put("title",b.getString("title")).put("count",b.getJSONArray("items").length()).toString();
                }
                payload=raw;show();
            }catch(Exception e){close();message("无法打开云题库，请稍后重试");}};
            if(openGate!=null)openGate.accept(action);else action.run();
        });
    }
    private void message(String s){Toast.makeText(activity,s,Toast.LENGTH_LONG).show();}
    private Button button(String title){
        Button b=new Button(activity);b.setText(title);b.setAllCaps(false);b.setTextSize(15);
        b.setBackgroundColor(Color.WHITE);b.setTextColor(Color.rgb(48,74,192));return b;
    }
    private void show(){
        final boolean account=accountMode;
        final String address=(account?ADDRESS+"&deviceSync=account":ADDRESS)+"&_t="+System.currentTimeMillis();
        final Dialog d=dialog=new Dialog(activity,android.R.style.Theme_Material_Light_NoActionBar);
        LinearLayout content=new LinearLayout(activity);content.setOrientation(LinearLayout.VERTICAL);
        content.setBackgroundColor(Color.WHITE);
        LinearLayout bar=new LinearLayout(activity);bar.setGravity(Gravity.CENTER_VERTICAL);
        Button back=button("‹ 返回"),reload=button("刷新");
        TextView label=new TextView(activity);label.setText(account?"账号与同步":"云题库");label.setGravity(Gravity.CENTER);label.setTextSize(17);
        label.setTextColor(Color.rgb(25,38,67));
        bar.addView(back);bar.addView(label,new LinearLayout.LayoutParams(0,-2,1));bar.addView(reload);
        content.addView(bar,new LinearLayout.LayoutParams(-1,-2));
        ProgressBar loading=new ProgressBar(activity,null,android.R.attr.progressBarStyleHorizontal);
        content.addView(loading,new LinearLayout.LayoutParams(-1,Math.max(2,(int)(2*activity.getResources().getDisplayMetrics().density))));
        final WebView view=cloud=new WebView(activity);
        content.addView(view,new LinearLayout.LayoutParams(-1,0,1));
        WebSettings settings=view.getSettings();
        settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);
        settings.setAllowContentAccess(false);settings.setAllowFileAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(view,false);
        back.setOnClickListener(v->d.dismiss());
        reload.setOnClickListener(v->{busy=false;CloudSdkFallback.clearMemoryCache();view.loadUrl((account?ADDRESS+"&deviceSync=account":ADDRESS)+"&_t="+System.currentTimeMillis());});
        view.setWebViewClient(new WebViewClient(){
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
                WebResourceResponse sdk=CloudSdkFallback.intercept(activity,r);
                return sdk!=null?sdk:super.shouldInterceptRequest(w,r);
            }
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                return !trusted(r.getUrl().toString());
            }
            @Override public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame())message("连接失败，请检查网络后点击刷新");
            }
            @Override public void onPageFinished(WebView w,String url){
                if(account||w!=cloud||!trusted(url)||!trusted(w.getUrl()))return;
                w.evaluateJavascript("!!(window.CoursePocketWeb&&window.CoursePocketWeb.attach("+meta+"))",ok->{
                    if(w==cloud&&!"true".equals(ok))message("云题库未就绪，请点击刷新");
                });
            }
        });
        view.setWebChromeClient(new WebChromeClient(){
            @Override public void onProgressChanged(WebView w,int value){
                loading.setProgress(value);loading.setVisibility(value>=100?View.INVISIBLE:View.VISIBLE);
            }
            @Override public boolean onJsPrompt(WebView w,String url,String msg,String initial,JsPromptResult result){
                if(w!=cloud||!trusted(url)||!trusted(w.getUrl())||!msg.startsWith("course-pocket:")){
                    result.cancel();return true;
                }
                result.confirm("ok");
                w.post(()->signal(w,msg.substring("course-pocket:".length())));
                return true;
            }
        });
        content.setOnApplyWindowInsetsListener((v,insets)->{
            if(Build.VERSION.SDK_INT>=30){
                android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(bars.left,bars.top,bars.right,bars.bottom);
                return WindowInsets.CONSUMED;
            }
            return insets;
        });
        d.setContentView(content);
        d.setOnDismissListener(ignored->{
            CookieManager.getInstance().flush();
            view.stopLoading();content.removeView(view);view.destroy();
            if(dialog==d){dialog=null;cloud=null;payload="";meta="null";busy=false;accountMode=false;if(accountClosed!=null)accountClosed.accept(account);}
        });
        d.show();
        Window win=d.getWindow();
        if(win!=null){
            win.setLayout(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.MATCH_PARENT);
            win.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        }
        view.loadUrl(address);
    }
    private void signal(WebView w,String kind){
        if(w!=cloud||!trusted(w.getUrl())||busy)return;
        if("account-signed-in".equals(kind)||"account-signed-out".equals(kind)){
            CookieManager.getInstance().flush();
            if(accountMode&&"account-signed-in".equals(kind))close();
            return;
        }
        if("choose".equals(kind)){deliver("choose");return;}
        if("upload".equals(kind)&&!payload.isEmpty()){
            busy=true;
            w.evaluateJavascript("window.CoursePocketWeb.upload("+JSONObject.quote(payload)+");true",ok->{if(w==cloud)busy=false;});
        }
        if("sent".equals(kind)){payload="";meta="null";}
        if("save".equals(kind)){
            busy=true;
            w.evaluateJavascript("window.CoursePocketWeb.take()",encoded->{
                busy=false;if(w!=cloud||!trusted(w.getUrl()))return;
                try{
                    Object value=new JSONTokener(encoded).nextValue();
                    if(value instanceof String&&((String)value).getBytes(StandardCharsets.UTF_8).length<=2097152){
                        deliver((String)value);return;
                    }
                }catch(Exception ignored){}
                message("无法保存，请确认单个题库不超过 2 MB");
            });
        }
    }
    private void deliver(String raw){
        close();
        if(local())owner.post(()->{
            if(local()&&!activity.isDestroyed())owner.evaluateJavascript("window.coursePocketResult&&window.coursePocketResult("+JSONObject.quote(raw)+")",null);
        });
    }
    void close(){if(dialog!=null)dialog.dismiss();}
}

