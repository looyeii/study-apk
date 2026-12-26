package org.codex.course.review;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.*;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

/** Keeps a user-started import process important and the CPU awake while the screen is off. */
public final class ImportService extends Service {
    private static final String CHANNEL="course-import";
    private static final int RUNNING=38101, COMPLETE=38102;
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    private static volatile ImportService instance;
    private static volatile String job="";
    private static volatile int percent=-1;
    private static volatile String estimate="预计时间计算中";
    private static volatile boolean finished;
    private PowerManager.WakeLock wake;
    private String activeJob="";

    static synchronized boolean begin(Context context,String id){
        if(!job.isEmpty()&&!finished)return false;
        job=id;percent=-1;estimate="预计时间计算中";finished=false;
        try{
            Intent intent=new Intent(context,ImportService.class).putExtra("job",id);
            if(Build.VERSION.SDK_INT>=26)context.startForegroundService(intent);
            else context.startService(intent);
            return true;
        }catch(RuntimeException e){job="";finished=true;return false;}
    }

    static void progress(String id,int value,String eta){
        if(!id.equals(job)||finished)return;
        percent=Math.max(-1,Math.min(100,value));
        estimate=eta==null?"预计时间计算中":eta.substring(0,Math.min(80,eta.length()));
        MAIN.post(()->{ImportService s=instance;if(s!=null&&!finished&&id.equals(job))s.refresh();});
    }

    static synchronized void finish(Context context,String id,boolean ok,boolean visible){
        if(!id.equals(job)||finished)return;
        finished=true;
        MAIN.post(()->{
            if(!id.equals(job))return;
            ImportService s=instance;
            if(s!=null){s.stopForeground(STOP_FOREGROUND_REMOVE);s.stopSelf();}
            if(!visible&&ok)notifyComplete(context.getApplicationContext());
        });
    }

    private static NotificationManager manager(Context c){return (NotificationManager)c.getSystemService(Context.NOTIFICATION_SERVICE);}
    private static void channel(Context c){
        if(Build.VERSION.SDK_INT>=26){
            NotificationChannel ch=new NotificationChannel(CHANNEL,"题库后台识别",NotificationManager.IMPORTANCE_LOW);
            ch.setDescription("显示题库扫描和识别进度");manager(c).createNotificationChannel(ch);
        }
    }
    private static PendingIntent open(Context c){
        Intent i=new Intent(c,StudyActivity.class).putExtra("openImport",true)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(c,38,i,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    private static Notification.Builder builder(Context c){
        Notification.Builder b=Build.VERSION.SDK_INT>=26?new Notification.Builder(c,CHANNEL):new Notification.Builder(c);
        return b.setSmallIcon(android.R.drawable.stat_sys_download).setContentIntent(open(c)).setOnlyAlertOnce(true);
    }
    private Notification running(){
        return builder(this).setContentTitle("课程随身练 · 正在识别")
            .setContentText((percent>=0?percent+"% · ":"")+estimate).setOngoing(true)
            .setProgress(100,Math.max(0,percent),percent<0).build();
    }
    private static void notifyComplete(Context c){
        if(Build.VERSION.SDK_INT>=33&&c.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)return;
        channel(c);
        try{
            manager(c).notify(COMPLETE,builder(c).setSmallIcon(android.R.drawable.stat_sys_download_done)
                .setContentTitle("课程随身练 · 识别完成").setContentText("点击查看预览").setAutoCancel(true).build());
        }catch(SecurityException ignored){}
    }
    @Override public void onCreate(){
        super.onCreate();instance=this;channel(this);
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        String id=intent==null?"":intent.getStringExtra("job");
        try{
            if(Build.VERSION.SDK_INT>=29)startForeground(RUNNING,running(),ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
            else startForeground(RUNNING,running());
            if(id==null||!id.equals(job)||finished){stopForeground(STOP_FOREGROUND_REMOVE);stopSelf(startId);return START_NOT_STICKY;}
            activeJob=id;
            if(wake==null){
                PowerManager pm=(PowerManager)getSystemService(POWER_SERVICE);
                wake=pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"CourseReview:Import");
                wake.setReferenceCounted(false);
                wake.acquire(6L*60*60*1000);
            }
        }catch(RuntimeException e){finished=true;stopSelf(startId);}
        return START_NOT_STICKY;
    }
    private void refresh(){
        try{manager(this).notify(RUNNING,running());}catch(RuntimeException ignored){}
    }
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onTimeout(int startId,int foregroundServiceType){
        finished=true;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();
    }
    @Override public void onDestroy(){
        if(wake!=null&&wake.isHeld())wake.release();wake=null;
        synchronized(ImportService.class){
            if(instance==this){instance=null;if(activeJob.equals(job))finished=true;}
        }
        super.onDestroy();
    }
}

/** An isolated bridge attached only to the importer WebView. */
final class ImportRuntime {
    private final Activity activity;
    private final WebView web;
    private volatile String id="";
    private volatile boolean visible=true;
    ImportRuntime(Activity activity,WebView web){this.activity=activity;this.web=web;web.addJavascriptInterface(this,"ImportRuntime");}
    void visible(boolean value){visible=value;}
    @JavascriptInterface public synchronized boolean begin(String token){
        if(token==null||!token.matches("[0-9-]+")||!id.isEmpty())return false;
        boolean started=ImportService.begin(activity,token);
        if(started){
            id=token;
            web.post(()->{if(Build.VERSION.SDK_INT>=26)web.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT,false);web.resumeTimers();});
        }
        return started;
    }
    @JavascriptInterface public void update(String token,int value,String eta){if(token.equals(id))ImportService.progress(token,value,eta);}
    @JavascriptInterface public synchronized void finish(String token,boolean ok){
        if(!token.equals(id))return;
        ImportService.finish(activity,token,ok,visible);id="";
    }
    synchronized void close(){
        if(!id.isEmpty()){ImportService.finish(activity,id,false,visible);id="";}
    }
}
