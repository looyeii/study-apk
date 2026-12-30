package org.codex.course.review;

import android.app.Activity;
import android.app.Dialog;
import android.content.*;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.nio.charset.*;
import java.util.UUID;
import java.util.regex.*;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONArray;
import org.json.JSONObject;
import org.json.JSONTokener;

final class BankTransfer {
    private static final int SAVE = 8051;
    private final Activity activity;
    private final WebView web;
    private File pending;
    private volatile boolean loading;
    private Dialog captureDialog;

    BankTransfer(Activity a, WebView w) {
        activity=a;
        web=w;
        w.addJavascriptInterface(this,"BankFiles");
        File[] files=a.getCacheDir().listFiles();
        if(files!=null) for(File f:files)
            if(f.getName().matches("bank-[a-f0-9-]{36}\\.json") && f.lastModified()<System.currentTimeMillis()-86400000L) f.delete();
    }
    private void reply(String id,String message,String content) {
        web.post(()->{
            if(activity.isDestroyed()) return;
            String args=JSONObject.quote(id)+","+JSONObject.quote(message)+","+JSONObject.quote(content);
            web.evaluateJavascript("window.bankReply && window.bankReply("+args+")",null);
        });
    }
    @JavascriptInterface public void readPage(String id,String address) {
        if(loading){ reply(id,"上一页还在读取，请稍后再试。","");return; }
        loading=true;
        new Thread(()->{
            try { reply(id,"",PublicPage.read(address)); }
            catch(Exception e){reply(id,"无法读取该网页。请用公开 HTTPS 网址，或尝试在内置页面打开提取。","");}
            finally{loading=false;}
        }).start();
    }
    @JavascriptInterface public void readImage(String id,String address) {
        new Thread(()->{
            try { reply(id,"",PublicPage.readImage(address)); }
            catch(Exception e){ reply(id,"图片加载失败",""); }
        }).start();
    }
    @JavascriptInterface public void capturePage(String id,String address) {
        new Thread(()->{
            final String target;
            try { target=PublicPage.validateUrl(address); }
            catch(Exception e){ reply(id,"请输入公开的 HTTPS 网址或公众号文章链接。",""); return; }
            activity.runOnUiThread(()->{
                if(activity.isFinishing()||activity.isDestroyed()||captureDialog!=null){
                    reply(id,"已有采集窗口打开，请先关闭后重试。","");
                    return;
                }
                final boolean[] settled={false};
                final Dialog d=captureDialog=new Dialog(activity,android.R.style.Theme_Material_Light_NoActionBar);
                LinearLayout content=new LinearLayout(activity);
                content.setOrientation(LinearLayout.VERTICAL);
                content.setBackgroundColor(Color.WHITE);

                float density=activity.getResources().getDisplayMetrics().density;
                LinearLayout bar=new LinearLayout(activity);
                bar.setGravity(Gravity.CENTER_VERTICAL);
                bar.setPadding((int)(8*density),(int)(6*density),(int)(8*density),(int)(6*density));
                bar.setBackgroundColor(Color.rgb(248,250,248));

                Button cancel=new Button(activity);
                cancel.setText("‹ 取消");cancel.setAllCaps(false);cancel.setTextSize(14);
                cancel.setBackgroundColor(Color.TRANSPARENT);cancel.setTextColor(Color.rgb(45,97,81));

                TextView label=new TextView(activity);
                label.setText("公众号 / 网页采集");label.setGravity(Gravity.CENTER);label.setTextSize(15);
                label.setTextColor(Color.rgb(31,44,39));

                Button extract=new Button(activity);
                extract.setText("提取本页题目");extract.setAllCaps(false);extract.setTextSize(14);
                extract.setBackgroundColor(Color.rgb(45,97,81));extract.setTextColor(Color.WHITE);
                extract.setPadding((int)(12*density),(int)(6*density),(int)(12*density),(int)(6*density));

                bar.addView(cancel);
                bar.addView(label,new LinearLayout.LayoutParams(0,-2,1));
                bar.addView(extract);
                content.addView(bar,new LinearLayout.LayoutParams(-1,-2));

                TextView tip=new TextView(activity);
                tip.setText("若页面出现微信验证，请先手动完成，待正文出现后点击右上角「提取本页题目」。");
                tip.setTextSize(12);tip.setTextColor(Color.rgb(91,107,100));
                tip.setBackgroundColor(Color.rgb(237,245,240));
                tip.setPadding((int)(12*density),(int)(6*density),(int)(12*density),(int)(6*density));
                content.addView(tip,new LinearLayout.LayoutParams(-1,-2));

                ProgressBar progress=new ProgressBar(activity,null,android.R.attr.progressBarStyleHorizontal);
                content.addView(progress,new LinearLayout.LayoutParams(-1,Math.max(2,(int)(2*density))));

                final WebView view=new WebView(activity);
                content.addView(view,new LinearLayout.LayoutParams(-1,0,1));
                WebSettings s=view.getSettings();
                s.setJavaScriptEnabled(true);
                s.setDomStorageEnabled(true);
                s.setAllowContentAccess(false);
                s.setAllowFileAccess(false);
                s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
                s.setJavaScriptCanOpenWindowsAutomatically(false);
                s.setSupportMultipleWindows(false);
                s.setUserAgentString(PublicPage.CHROME_MOBILE_UA);

                view.setWebViewClient(new WebViewClient(){
                    @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                        String scheme=r.getUrl()!=null?r.getUrl().getScheme():null;
                        return !("https".equalsIgnoreCase(scheme)||"http".equalsIgnoreCase(scheme));
                    }
                });
                view.setWebChromeClient(new WebChromeClient(){
                    @Override public void onProgressChanged(WebView w,int value){
                        progress.setProgress(value);
                        progress.setVisibility(value>=100?View.INVISIBLE:View.VISIBLE);
                    }
                });

                cancel.setOnClickListener(v->d.dismiss());
                extract.setOnClickListener(v->{
                    extract.setEnabled(false);
                    extract.setText("提取中…");
                    view.evaluateJavascript(
                        "(function(){var c=document.getElementById('js_content');var t=document.getElementById('activity-name');"+
                        "if(c){return '<!doctype html><meta charset=\"utf-8\"><h1 id=\"activity-name\">'+(t?t.textContent:'')+'</h1><div id=\"js_content\">'+c.innerHTML+'</div>';}"+
                        "return document.documentElement.outerHTML;})()",
                        encoded->{
                            if(settled[0]) return;
                            settled[0]=true;
                            String html="";
                            try {
                                Object val=new JSONTokener(encoded).nextValue();
                                if(val instanceof String) html=PublicPage.compactWeChatHtml((String)val,target);
                            } catch(Exception ignored){}
                            d.dismiss();
                            if(html.isEmpty()) reply(id,"未能提取到页面内容，请等待正文加载完成后重试。","");
                            else reply(id,"",html);
                        });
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
                    view.stopLoading();content.removeView(view);view.destroy();
                    if(captureDialog==d) captureDialog=null;
                    if(!settled[0]){ settled[0]=true; reply(id,"已取消网页采集",""); }
                });
                d.show();
                Window win=d.getWindow();
                if(win!=null){
                    win.setLayout(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.MATCH_PARENT);
                    win.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
                }
                java.util.Map<String,String> headers=new java.util.HashMap<>();
                if(PublicPage.isWeChatHost(Uri.parse(target).getHost())) headers.put("Referer","https://mp.weixin.qq.com/");
                view.loadUrl(target,headers);
            });
        }).start();
    }
    @JavascriptInterface public void capturePageImages(String id,String address) {
        new Thread(()->{
            final String target;
            try { target=PublicPage.validateUrl(address); }
            catch(Exception e){ reply(id,"请输入公开的 HTTPS 网址或公众号文章链接。",""); return; }
            final boolean isWx=PublicPage.isWeChatHost(Uri.parse(target).getHost());
            activity.runOnUiThread(()->{
                if(activity.isFinishing()||activity.isDestroyed()){
                    reply(id,"页面已关闭","");
                    return;
                }
                final ViewGroup root=(ViewGroup)activity.getWindow().getDecorView();
                final int viewW=900, viewH=1600, overlap=100, step=viewH-overlap, maxTiles=18;
                final WebView view=new WebView(activity);
                view.setAlpha(0f);
                view.setTranslationX(-10000f);
                view.setFocusable(false);
                view.setClickable(false);
                view.setBackgroundColor(Color.WHITE);
                WebSettings s=view.getSettings();
                s.setJavaScriptEnabled(true);
                s.setDomStorageEnabled(true);
                s.setAllowContentAccess(false);
                s.setAllowFileAccess(false);
                s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
                s.setJavaScriptCanOpenWindowsAutomatically(false);
                s.setSupportMultipleWindows(false);
                s.setUseWideViewPort(true);
                s.setLoadWithOverviewMode(true);
                s.setUserAgentString(PublicPage.CHROME_MOBILE_UA);
                root.addView(view,new ViewGroup.LayoutParams(viewW,viewH));

                final boolean[] settled={false};
                final Runnable cleanup=()->{
                    try { view.stopLoading(); root.removeView(view); view.destroy(); } catch(Exception ignored){}
                };
                final java.util.function.BiConsumer<String,String> done=(err,body)->{
                    if(settled[0]) return;
                    settled[0]=true;
                    cleanup.run();
                    reply(id,err,body);
                };
                final Runnable timeout=()->done.accept("后台渲染网页超时，请稍后重试或复制正文粘贴。","");
                view.postDelayed(timeout,45000);

                final Runnable startCapture=new Runnable(){
                    boolean started=false;
                    @Override public void run(){
                        if(started||settled[0]) return;
                        started=true;
                        String inspectJs="(function(){"
                            +"var html=document.documentElement?document.documentElement.outerHTML:'';"
                            +"var jc=document.querySelector('#js_content');"
                            +"var bt=((jc||document.body)?(jc||document.body).innerText:'').trim();"
                            +"var te=document.querySelector('#activity-name')||document.querySelector('h1.rich_media_title');"
                            +"var title=(te?te.textContent:(document.querySelector('meta[property=\"og:title\"]')?.getAttribute('content')||document.title||'')).trim();"
                            +"var vh=/wappoc_appmsgcaptcha|环境异常|访问过于频繁|请在微信客户端打开链接|cf-browser-verification|Just a moment|人机验证|安全验证/i.test(html);"
                            +"var nv=vh&&bt.length<160;"
                            +"var pics=[];"
                            +"if(bt.length<40){"
                            +"var b=html.match(/picture_page_info_list\\s*=\\s*\\[([\\s\\S]*?)\\]\\.slice\\(/i)||html.match(/picture_page_info_list\\s*=\\s*\\[([\\s\\S]*?)\\]\\s*;/i);"
                            +"if(b){var seen={};var re=/cdn_url\\s*:\\s*(?:JsDecode\\()?\\s*['\"]([^'\"]+)['\"]/gi,m;"
                            +"while((m=re.exec(b[1]))!==null){var u=m[1].replace(/\\\\x26/gi,'&').replace(/\\\\\\//g,'/').replace(/&amp;/g,'&');"
                            +"if(/^http:\\/\\/mmbiz\\.qpic\\.cn\\//i.test(u))u='https://'+u.slice(7);"
                            +"if(/^https:\\/\\/mmbiz\\.qpic\\.cn\\//i.test(u)&&!seen[u]){seen[u]=1;pics.push(u);}}}}"
                            +"return JSON.stringify({title:title,needsVerify:nv,picUrls:pics.slice(0,30)});})()";
                        view.evaluateJavascript(inspectJs, raw->{
                            if(settled[0]) return;
                            try {
                                String jsonStr=(String)new JSONTokener(raw).nextValue();
                                JSONObject meta=new JSONObject(jsonStr);
                                final String pageTitle=meta.optString("title","");
                                if(meta.optBoolean("needsVerify",false)){
                                    view.removeCallbacks(timeout);
                                    JSONObject res=new JSONObject().put("title",pageTitle).put("tiles",new JSONArray()).put("needsVerify",true).put("mode","verify");
                                    done.accept("",res.toString());
                                    return;
                                }
                                JSONArray picUrls=meta.optJSONArray("picUrls");
                                if(picUrls!=null&&picUrls.length()>0){
                                    view.removeCallbacks(timeout);
                                    cleanup.run();
                                    new Thread(()->{
                                        try {
                                            JSONArray tiles=new JSONArray();
                                            for(int i=0;i<picUrls.length();i++){
                                                try { tiles.put(PublicPage.readImage(picUrls.getString(i))); } catch(Exception ignored){}
                                            }
                                            JSONObject res=new JSONObject().put("title",pageTitle).put("tiles",tiles).put("needsVerify",false).put("mode","wechat-images");
                                            if(!settled[0]){ settled[0]=true; reply(id,"",res.toString()); }
                                        } catch(Exception ex){
                                            if(!settled[0]){ settled[0]=true; reply(id,"下载网页图片失败",""); }
                                        }
                                    }).start();
                                    return;
                                }
                                String prepJs="(function(){"
                                    +"document.querySelectorAll('.qr_code_pc,.js_qrcode_img,.rich_media_meta_list,#js_pc_qr_code,.weui-dialog,.rich_media_tool,#js_tags_preview_toast,.rich_media_area_extra').forEach(function(e){e.remove();});"
                                    +"document.querySelectorAll('img').forEach(function(img){"
                                    +"var l=img.getAttribute('data-src')||img.getAttribute('data-original')||img.getAttribute('data-actualsrc');"
                                    +"if(l&&(!img.src||img.src.indexOf('data:')===0||img.src!==l)){img.src=l.replace(/^http:\\/\\/mmbiz\\.qpic\\.cn\\//i,'https://mmbiz.qpic.cn/');}"
                                    +"img.loading='eager';});"
                                    +"document.querySelectorAll('*').forEach(function(el){var p=getComputedStyle(el).position;if(p==='fixed'||p==='sticky')el.style.setProperty('visibility','hidden','important');});"
                                    +"var t=document.querySelector('#js_content')||document.querySelector('article,main,[role=\"main\"]');"
                                    +"var fh=Math.max(document.documentElement.scrollHeight||0,(document.body&&document.body.scrollHeight)||0,1200);"
                                    +"if(t){var r=t.getBoundingClientRect();var top=Math.max(0,Math.floor(r.top+window.scrollY-16));var bot=Math.min(fh,Math.ceil(r.bottom+window.scrollY+16));if(bot-top>=160)return JSON.stringify({startY:top,endY:bot,fullH:fh});}"
                                    +"return JSON.stringify({startY:0,endY:fh,fullH:fh});})()";
                                view.evaluateJavascript(prepJs, bRaw->{
                                    if(settled[0]) return;
                                    view.postDelayed(()->{
                                        if(settled[0]) return;
                                        try {
                                            String bStr=(String)new JSONTokener(bRaw).nextValue();
                                            JSONObject b=new JSONObject(bStr);
                                            final float scale=view.getScale()>0?view.getScale():1f;
                                            final int startPx=Math.max(0,Math.round(b.optInt("startY",0)*scale));
                                            final int endPx=Math.min(Math.max(startPx+viewH,Math.round(b.optInt("endY",viewH)*scale)), startPx+maxTiles*step+overlap);
                                            final JSONArray tiles=new JSONArray();
                                            final int[] curY={startPx};
                                            final int[] prevY={-1};
                                            final Runnable grabNext=new Runnable(){
                                                @Override public void run(){
                                                    if(settled[0]) return;
                                                    if(curY[0]>=endPx||tiles.length()>=maxTiles){
                                                        view.removeCallbacks(timeout);
                                                        try {
                                                            JSONObject res=new JSONObject().put("title",pageTitle).put("tiles",tiles).put("needsVerify",false).put("mode","offscreen-tiles");
                                                            done.accept("",res.toString());
                                                        } catch(Exception ex){ done.accept("网页截图打包失败",""); }
                                                        return;
                                                    }
                                                    view.scrollTo(0,curY[0]);
                                                    view.postDelayed(()->{
                                                        if(settled[0]) return;
                                                        int actualY=view.getScrollY();
                                                        if(prevY[0]>=0&&actualY<=prevY[0]){
                                                            curY[0]=endPx;
                                                            run();
                                                            return;
                                                        }
                                                        try {
                                                            Bitmap bmp=Bitmap.createBitmap(viewW,viewH,Bitmap.Config.RGB_565);
                                                            Canvas c=new Canvas(bmp);
                                                            c.drawColor(Color.WHITE);
                                                            c.translate(0,-actualY);
                                                            view.draw(c);
                                                            ByteArrayOutputStream bos=new ByteArrayOutputStream();
                                                            bmp.compress(Bitmap.CompressFormat.JPEG,82,bos);
                                                            bmp.recycle();
                                                            byte[] bytes=bos.toByteArray();
                                                            if(bytes.length>1024){
                                                                tiles.put("data:image/jpeg;base64,"+Base64.encodeToString(bytes,Base64.NO_WRAP));
                                                            }
                                                        } catch(Throwable ignored){}
                                                        prevY[0]=actualY;
                                                        if(actualY+viewH>=endPx){
                                                            curY[0]=endPx;
                                                        } else {
                                                            curY[0]=actualY+step;
                                                        }
                                                        run();
                                                    },110);
                                                }
                                            };
                                            grabNext.run();
                                        } catch(Exception ex){
                                            view.removeCallbacks(timeout);
                                            done.accept("后台截屏失败","");
                                        }
                                    },600);
                                });
                            } catch(Exception ex){
                                view.removeCallbacks(timeout);
                                done.accept("网页分析失败","");
                            }
                        });
                    }
                };

                view.setWebViewClient(new WebViewClient(){
                    @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                        String scheme=r.getUrl()!=null?r.getUrl().getScheme():null;
                        return !("https".equalsIgnoreCase(scheme)||"http".equalsIgnoreCase(scheme));
                    }
                    @Override public void onPageFinished(WebView w,String u){
                        view.postDelayed(startCapture,450);
                    }
                });
                view.postDelayed(startCapture,15000);
                java.util.Map<String,String> headers=new java.util.HashMap<>();
                if(isWx) headers.put("Referer","https://mp.weixin.qq.com/");
                view.loadUrl(target,headers);
            });
        }).start();
    }
    @JavascriptInterface public void output(String title,String json,boolean share) {
        try {
            byte[] bytes=json.getBytes(StandardCharsets.UTF_8);
            if(bytes.length>24*1024*1024) throw new IOException();
            File file=new File(activity.getCacheDir(),"bank-"+UUID.randomUUID()+".json");
            try(FileOutputStream stream=new FileOutputStream(file)){stream.write(bytes);}
            activity.runOnUiThread(()->{
                try {
                    if(share){
                        Uri uri=Uri.parse("content://org.codex.course.review.banks/"+file.getName());
                        Intent send=new Intent(Intent.ACTION_SEND).setType("application/json")
                            .putExtra(Intent.EXTRA_STREAM,uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                        send.setClipData(ClipData.newRawUri("题库",uri));
                        activity.startActivity(Intent.createChooser(send,"分享题库"));
                    } else {
                        pending=file;
                        Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                            .setType("application/json").putExtra(Intent.EXTRA_TITLE,title+".json");
                        activity.startActivityForResult(save,SAVE);
                    }
                } catch(Exception e){reply("export","无法打开文件管理器或分享面板。","");}
            });
        } catch(Exception e){reply("export","导出失败，请检查剩余空间和题库大小。","");}
    }
    boolean result(int code,int result,Intent data) {
        if(code!=SAVE || pending==null) return false;
        final File file=pending;
        pending=null;
        if(result==Activity.RESULT_OK && data!=null && data.getData()!=null) new Thread(()->{
            try(InputStream in=new FileInputStream(file);OutputStream out=activity.getContentResolver().openOutputStream(data.getData())){
                byte[] buf=new byte[32768];
                for(int n;(n=in.read(buf))!=-1;) out.write(buf,0,n);
                out.flush();
            }catch(Exception e){ reply("export","保存失败，请重试。","");return; }
            reply("export","题库已保存。","");
        }).start();
        return true;
    }
}

// Fetch public pages and WeChat content images safely with SSRF checks.
final class PublicPage {
    static final String CHROME_MOBILE_UA="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";
    private static final Pattern SCRIPT_TAG=Pattern.compile("(?is)<script\\b[^>]*>.*?</script>");
    private static final Pattern STYLE_TAG=Pattern.compile("(?is)<style\\b[^>]*>.*?</style>");

    static boolean isWeChatHost(String host) {
        if(host==null) return false;
        String h=host.toLowerCase();
        return h.equals("mp.weixin.qq.com")||h.endsWith(".mp.weixin.qq.com")||h.equals("mmbiz.qpic.cn")||h.endsWith(".mmbiz.qpic.cn");
    }
    static String normalizeAddress(String raw) {
        String s=raw==null?"":raw.trim();
        if(s.regionMatches(true,0,"http://",0,7))
            s="https://"+s.substring(7);
        return s;
    }
    static String validateUrl(String address) throws IOException {
        URL url=new URL(normalizeAddress(address));
        if(!url.getProtocol().equals("https")||url.getUserInfo()!=null||url.getHost().isEmpty()
                || (url.getPort()!=-1 && url.getPort()!=443)) throw new IOException();
        for(InetAddress a:InetAddress.getAllByName(url.getHost())){
            if(a.isAnyLocalAddress()||a.isLoopbackAddress()||a.isLinkLocalAddress()||a.isSiteLocalAddress()
               ||a.isMulticastAddress()||(a instanceof Inet6Address && (a.getAddress()[0]&254)==252)) throw new IOException();
        }
        return url.toString();
    }
    // WeChat articles bundle ~4.4 MB of inline runtime scripts; strip non-metadata scripts
    // before passing HTML over WebView evaluateJavascript to keep memory and latency low.
    static String compactWeChatHtml(String html,String address) {
        if(html==null||html.length()<200000||!isWeChatHost(Uri.parse(address).getHost())) return html;
        String noStyle=STYLE_TAG.matcher(html).replaceAll("");
        Matcher m=SCRIPT_TAG.matcher(noStyle);
        StringBuffer sb=new StringBuffer();
        while(m.find()){
            String block=m.group();
            if(block.contains("picture_page_info_list")||block.contains("msg_title")){
                m.appendReplacement(sb,Matcher.quoteReplacement(block));
            }else{
                m.appendReplacement(sb,"");
            }
        }
        m.appendTail(sb);
        return sb.toString();
    }
    static String read(String address) throws IOException {
        URL url=new URL(validateUrl(address));
        for(int i=0;i<6;i++){
            validateUrl(url.toString());
            HttpsURLConnection con=(HttpsURLConnection)url.openConnection();
            try {
                con.setInstanceFollowRedirects(false);
                con.setConnectTimeout(12000); con.setReadTimeout(25000);
                con.setRequestProperty("Accept","text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.5");
                con.setRequestProperty("Accept-Language","zh-CN,zh;q=0.9");
                con.setRequestProperty("User-Agent",CHROME_MOBILE_UA);
                if(isWeChatHost(url.getHost())) con.setRequestProperty("Referer","https://mp.weixin.qq.com/");
                int status=con.getResponseCode();
                if(status>=300 && status<400){
                    String loc=con.getHeaderField("Location");
                    if(loc==null) throw new IOException();
                    url=new URL(url,normalizeAddress(loc));continue;
                }
                if(status!=200) throw new IOException();
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                try(InputStream in=con.getInputStream()){
                    byte[] buf=new byte[32768];
                    for(int n;(n=in.read(buf))!=-1;){
                        if(bytes.size()+n>24*1024*1024) throw new IOException();
                        bytes.write(buf,0,n);
                    }
                }
                byte[] body=bytes.toByteArray();
                String header=con.getContentType()+" "+new String(body,0,Math.min(4096,body.length),StandardCharsets.ISO_8859_1);
                Matcher m=Pattern.compile("(?i)charset\\s*=\\s*['\"]?([a-z0-9_-]+)").matcher(header);
                String charset=m.find()?m.group(1):"UTF-8";
                String decoded=new String(body,charset.matches("(?i)gb.*")?"GB18030":charset);
                return compactWeChatHtml(decoded,url.toString());
            } finally { con.disconnect(); }
        }
        throw new IOException();
    }
    static String readImage(String address) throws IOException {
        URL url=new URL(validateUrl(address));
        for(int i=0;i<5;i++){
            validateUrl(url.toString());
            HttpsURLConnection con=(HttpsURLConnection)url.openConnection();
            try {
                con.setInstanceFollowRedirects(false);
                con.setConnectTimeout(10000); con.setReadTimeout(20000);
                con.setRequestProperty("Accept","image/avif,image/webp,image/apng,image/*,*/*;q=0.8");
                con.setRequestProperty("Accept-Language","zh-CN,zh;q=0.9");
                con.setRequestProperty("User-Agent",CHROME_MOBILE_UA);
                if(isWeChatHost(url.getHost())) con.setRequestProperty("Referer","https://mp.weixin.qq.com/");
                int status=con.getResponseCode();
                if(status>=300 && status<400){
                    String loc=con.getHeaderField("Location");
                    if(loc==null) throw new IOException();
                    url=new URL(url,normalizeAddress(loc));continue;
                }
                if(status!=200) throw new IOException();
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                try(InputStream in=con.getInputStream()){
                    byte[] buf=new byte[16384];
                    for(int n;(n=in.read(buf))!=-1;){
                        if(bytes.size()+n>8*1024*1024) throw new IOException();
                        bytes.write(buf,0,n);
                    }
                }
                byte[] body=bytes.toByteArray();
                if(body.length<128) throw new IOException();
                String ct=con.getContentType();
                String mime="image/jpeg";
                if(ct!=null){
                    String base=ct.split(";")[0].trim().toLowerCase();
                    if(base.equals("image/png")||base.equals("image/jpeg")||base.equals("image/webp")||base.equals("image/gif")) mime=base;
                    else if(base.equals("image/jpg")) mime="image/jpeg";
                } else {
                    String lower=url.toString().toLowerCase();
                    if(lower.contains("wx_fmt=png")||lower.endsWith(".png")) mime="image/png";
                    else if(lower.contains("wx_fmt=webp")||lower.endsWith(".webp")) mime="image/webp";
                    else if(lower.contains("wx_fmt=gif")||lower.endsWith(".gif")) mime="image/gif";
                }
                return "data:"+mime+";base64,"+Base64.encodeToString(body,Base64.NO_WRAP);
            } finally { con.disconnect(); }
        }
        throw new IOException();
    }
}
