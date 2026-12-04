package com.nexus.logterminal;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.*;
import android.view.*;
import android.widget.*;
import androidx.core.content.FileProvider;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.*;
import rikka.shizuku.Shizuku;

public final class MainActivity extends Activity {
    private static final String GAME = "com.oldguys.mobile056";
    private static final String BUILDER = "com.termux";
    private static final String DESCRIPTOR = "com.nexus.logterminal.Shell";
    private static final int RUN = IBinder.FIRST_CALL_TRANSACTION, STOP = RUN + 1;
    private static final int DESTROY = 16777115;
    private static final int PREVIEW = 48000, LIMIT = 8 * 1024 * 1024;
    private static final int DARK = 0xff10151c, PANEL = 0xff1b2632, INK = 0xffe6eef7, BLUE = 0xff77caff;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private EditText command;
    private TextView status, output;
    private ScrollView console;
    private Spinner mode;
    private Button runButton, stopButton, shareButton;
    private volatile IBinder remote;
    private boolean binding, closed;
    private Session current;
    private int nextId;
    private long shownRevision = -1;
    private Shizuku.UserServiceArgs args;
    private final Shizuku.OnBinderReceivedListener received = () -> ui.post(this::connectionStatus);
    private final Shizuku.OnBinderDeadListener dead = () -> ui.post(() -> {
        remote = null; binding = false; connectionStatus();
    });
    private final Shizuku.OnRequestPermissionResultListener permission = (request, result) -> ui.post(() -> {
        if (closed || request != 9) return;
        if (result == PackageManager.PERMISSION_GRANTED) connect();
        else status.setText("Permissão do Shizuku negada.");
    });
    private final ServiceConnection connection = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName name, IBinder service) {
            ui.post(() -> { if (!closed) { remote = service; binding = false; connectionStatus(); } });
        }
        @Override public void onServiceDisconnected(ComponentName name) {
            ui.post(() -> { remote = null; binding = false; connectionStatus(); });
        }
    };

    private static class Session {
        final int id;
        final String cmd;
        final File file;
        final IBinder binder;
        final StringBuilder preview = new StringBuilder();
        volatile Process local;
        volatile boolean cancelled, running = true;
        volatile String result = "Executando…";
        long revision;
        Session(int id, String cmd, File file, IBinder binder) {
            this.id=id; this.cmd=cmd; this.file=file; this.binder=binder;
        }
        synchronized void add(String s) {
            preview.append(s);
            if (preview.length() > PREVIEW) preview.delete(0, preview.length() - PREVIEW);
            revision++;
        }
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(DARK);
        getWindow().setNavigationBarColor(DARK);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        args = new Shizuku.UserServiceArgs(new ComponentName(this, ShellService.class))
            .processNameSuffix("shell").daemon(false).version(1);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(DARK);
        int pad = dp(12);
        root.setPadding(pad,pad,pad,pad);
        root.setOnApplyWindowInsetsListener((view,insets) -> {
            view.setPadding(pad + insets.getSystemWindowInsetLeft(),
                pad + insets.getSystemWindowInsetTop(), pad + insets.getSystemWindowInsetRight(),
                pad + insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        setContentView(root);
        TextView title = text("NEXUS / LOG TERMINAL", 21, BLUE);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        root.addView(title);
        status = text("Inicializando…", 12, INK);
        root.addView(status);
        LinearLayout connectRow = row(root);
        mode = new Spinner(this);
        ArrayAdapter<String> modes = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item,
                new String[]{"Shizuku / ADB shell", "Shell local do app"});
        modes.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        mode.setAdapter(modes);
        connectRow.addView(mode, new LinearLayout.LayoutParams(0,dp(48),1));
        button(connectRow,"Conectar",v->connect());
        button(connectRow,"Shizuku",v->openShizuku());
        mode.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> p, android.view.View v,int i,long id) { connectionStatus(); }
            public void onNothingSelected(AdapterView<?> p) {}
        });
        HorizontalScrollView chips = new HorizontalScrollView(this);
        chips.setHorizontalScrollBarEnabled(false);
        LinearLayout presets = new LinearLayout(this);
        chips.addView(presets);
        root.addView(chips);
        button(presets,"OLD GUYS",v->preset(gameSnapshot()));
        button(presets,"BUILDER",v->preset(builderSnapshot()));
        button(presets,"CRASH",v->preset("logcat -d -b crash -v threadtime -t 6000; dumpsys activity exit-info "+GAME));
        button(presets,"AO VIVO",v->preset("exec logcat -v threadtime -b main -b system -b crash ReStumbled:V Unity:V AndroidRuntime:V libc:F DEBUG:V '*:S'"));
        button(presets,"TUDO",v->preset("for b in crash main system events; do echo ==== $b ====; logcat -d -b \"$b\" -v threadtime -t 12000; done"));
        command = new EditText(this);
        command.setTextColor(INK); command.setHintTextColor(0xff94a3b8);
        command.setTypeface(Typeface.MONOSPACE);
        command.setTextSize(13); command.setMinLines(1); command.setMaxLines(4);
        command.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE |
                android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        command.setHint("Digite um comando: id, logcat, dumpsys, ls…");
        command.setBackgroundColor(PANEL);
        command.setPadding(dp(10),dp(8),dp(10),dp(8));
        root.addView(command,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout controls = row(root);
        runButton=button(controls,"Executar",v->start());
        stopButton=button(controls,"Parar",v->stop());
        button(controls,"Limpar",v->{ if(current==null || !current.running){ current=null; output.setText(""); shownRevision=-1; refreshButtons(); connectionStatus(); } });
        button(controls,"Copiar",v->{
            android.content.ClipboardManager cb=(android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
            cb.setPrimaryClip(ClipData.newPlainText("Nexus terminal",output.getText().toString()));
            Toast.makeText(this,"Trecho visível copiado",Toast.LENGTH_SHORT).show();
        });
        shareButton=button(controls,"TXT",v->exportOptions());
        console=new ScrollView(this);
        console.setFillViewport(true);
        console.setBackgroundColor(0xff090e14);
        output=text("",12,0xffb9f5cf);
        output.setTypeface(Typeface.MONOSPACE);
        output.setTextIsSelectable(true);
        output.setPadding(dp(9),dp(8),dp(9),dp(8));
        console.addView(output,new ScrollView.LayoutParams(-1,-2));
        root.addView(console,new LinearLayout.LayoutParams(-1,0,1));
        TextView hint=text("TXT salva ou compartilha o arquivo completo após Parar. Logs podem conter dados privados.",11,0xff9caabd);
        root.addView(hint);
        refreshButtons();
        Shizuku.addBinderReceivedListenerSticky(received);
        Shizuku.addBinderDeadListener(dead);
        Shizuku.addRequestPermissionResultListener(permission);
        connectionStatus();
        ui.post(tick);
    }
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView text(String s,int size,int color){ TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);return t;}
    private LinearLayout row(LinearLayout parent){ LinearLayout r=new LinearLayout(this);r.setGravity(Gravity.CENTER_VERTICAL);parent.addView(r,new LinearLayout.LayoutParams(-1,-2));return r;}
    private Button button(LinearLayout row,String label,View.OnClickListener listener){
        Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextSize(12);
        b.setMinWidth(0);b.setMinimumWidth(0);b.setPadding(dp(7),0,dp(7),0);
        b.setOnClickListener(listener);row.addView(b,new LinearLayout.LayoutParams(-2,dp(46)));return b;
    }
    private void preset(String s){command.setText(s);command.setSelection(0);}
    private String gameSnapshot(){
        return "echo ==== OLD GUYS 0.56 ====; date; id; echo ==== PIDs ====; pidof "+GAME+
            "; echo ==== CRASH ====; logcat -d -b crash -v threadtime -t 6000"+
            "; echo ==== ENCERRAMENTOS ====; dumpsys activity exit-info "+GAME+
            "; echo ==== TAGS DO JOGO ====; logcat -d -b main -b system -v threadtime -t 16000 ReStumbled:V Unity:V AndroidRuntime:V libc:F DEBUG:V '*:S'"+
            "; for p in $(pidof "+GAME+"); do echo ==== PID $p ====; logcat -d -b main -b system -v threadtime --pid=$p -t 12000; done";
    }
    private String builderSnapshot(){
        return "echo ==== BUILDER MOBILE ====; date; id; echo ==== PIDs ====; pidof "+BUILDER+
            "; echo ==== CRASH ====; logcat -d -b crash -v threadtime -t 6000"+
            "; echo ==== ENCERRAMENTOS ====; dumpsys activity exit-info "+BUILDER+
            "; for p in $(pidof "+BUILDER+"); do echo ==== PID $p ====; logcat -d -b main -b system -v threadtime --pid=$p -t 12000; done"+
            "; echo ==== LOGS DO BUILDER / SISTEMA ====; logcat -d -b main -b system -v threadtime -t 16000 | grep -Ei 'com\\.termux|restumbled|builder|clang|ndk|AndroidRuntime|fatal'";
    }
    private void openShizuku(){
        Intent launch=getPackageManager().getLaunchIntentForPackage("moe.shizuku.privileged.api");
        if(launch!=null)startActivity(launch);
        else {
            try {startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://shizuku.rikka.app/")));}
            catch(ActivityNotFoundException e){status.setText("Instale o Shizuku e inicie-o pela depuração sem fio.");}
        }
    }
    private void connectionStatus(){
        if(closed || status==null || mode==null || (current!=null&&current.running))return;
        if(mode.getSelectedItemPosition()==1)status.setText("Shell local — logs de outros apps dependem de READ_LOGS.");
        else if(remote!=null&&remote.isBinderAlive())status.setText("Shizuku conectado — comandos com privilégios autorizados.");
        else if(binding)status.setText("Conectando ao serviço Shizuku…");
        else if(Shizuku.pingBinder())status.setText("Shizuku disponível — toque em Conectar.");
        else status.setText("Shizuku não iniciado. Abra-o e ative a depuração sem fio.");
    }
    private void connect(){
        if(closed)return;
        try{
            if(!Shizuku.pingBinder()){status.setText("Inicie o Shizuku antes de conectar.");return;}
            if(Shizuku.isPreV11()){status.setText("Atualize o Shizuku para uma versão atual.");return;}
            if(Shizuku.checkSelfPermission()!=PackageManager.PERMISSION_GRANTED){
                Shizuku.requestPermission(9);return;
            }
            if(remote!=null&&remote.isBinderAlive()){mode.setSelection(0);connectionStatus();return;}
            if(binding)return;
            binding=true;mode.setSelection(0);connectionStatus();
            Shizuku.bindUserService(args,connection);
            ui.postDelayed(()->{if(binding&&remote==null){binding=false;status.setText("Shizuku não respondeu; tente Conectar novamente.");}},10000);
        }catch(Exception e){binding=false;status.setText("Shizuku: "+e.getMessage());}
    }
    private void start(){
        if(current!=null&&current.running)return;
        String cmd=command.getText().toString().trim();
        if(cmd.isEmpty())return;
        IBinder binder=null;
        if(mode.getSelectedItemPosition()==0){
            binder=remote;
            if(binder==null||!binder.isBinderAlive()){connect();return;}
        }
        File dir=new File(getFilesDir(),"logs");
        if(!dir.exists()&&!dir.mkdirs()){status.setText("Não foi possível criar a pasta de logs.");return;}
        File[] old=dir.listFiles((d,n)->n.endsWith(".txt"));
        if(old!=null){
            Arrays.sort(old,Comparator.comparingLong(File::lastModified).reversed());
            for(int i=9;i<old.length;i++)old[i].delete();
        }
        String stamp=new SimpleDateFormat("yyyyMMdd-HHmmss-SSS",Locale.US).format(new Date());
        Session s=new Session(++nextId,cmd,new File(dir,"NexusLogs-"+stamp+".txt"),binder);
        current=s;shownRevision=-1;output.setText("");status.setText("Executando…");
        refreshButtons();
        try{startForegroundService(new Intent(this,KeepAlive.class));}
        catch(RuntimeException e){s.add("[Aviso: captura em segundo plano não protegida: "+e.getMessage()+"]\n");}
        new Thread(()->execute(s),"terminal-reader").start();
        ui.postDelayed(()->{if(current==s&&s.running){s.result="Limite de 15 minutos";stop();}},15*60*1000L);
    }
    private static ParcelFileDescriptor remoteOpen(IBinder binder,int id,String cmd)throws RemoteException{
        Parcel data=Parcel.obtain(),reply=Parcel.obtain();
        try{
            data.writeInterfaceToken(DESCRIPTOR);data.writeInt(id);data.writeString(cmd);
            if(!binder.transact(RUN,data,reply,0))throw new RemoteException("Serviço indisponível");
            reply.readException();return reply.readTypedObject(ParcelFileDescriptor.CREATOR);
        }finally{data.recycle();reply.recycle();}
    }
    private static void remoteStop(IBinder binder,int id){
        Parcel data=Parcel.obtain(),reply=Parcel.obtain();
        try{data.writeInterfaceToken(DESCRIPTOR);data.writeInt(id);binder.transact(STOP,data,reply,0);reply.readException();}
        catch(Exception ignored){}finally{data.recycle();reply.recycle();}
    }
    private void execute(Session s){
        try(Writer w=new BufferedWriter(new OutputStreamWriter(new FileOutputStream(s.file),StandardCharsets.UTF_8))){
            String header="NEXUS LOG TERMINAL\n"+new Date()+"\nModo: "+(s.binder==null?"local":"Shizuku")+"\n$ "+s.cmd+"\n\n";
            w.write(header);s.add(header);
            InputStream input;
            if(s.cancelled)throw new InterruptedIOException("cancelado");
            if(s.binder!=null){
                ParcelFileDescriptor fd=remoteOpen(s.binder,s.id,s.cmd);
                if(fd==null)throw new IOException("Serviço não retornou uma saída.");
                input=new ParcelFileDescriptor.AutoCloseInputStream(fd);
            }else{
                s.local=new ProcessBuilder("/system/bin/sh","-c",s.cmd).directory(getFilesDir()).redirectErrorStream(true).start();
                s.local.getOutputStream().close();input=s.local.getInputStream();
            }
            try(Reader r=new InputStreamReader(input,StandardCharsets.UTF_8)){
                char[] buf=new char[8192];int count=0,n;
                while(!s.cancelled&&(n=r.read(buf))!=-1){
                    int allowed=Math.min(n,LIMIT-count);
                    if(allowed>0){String chunk=new String(buf,0,allowed);w.write(chunk);s.add(chunk);count+=allowed;}
                    if(count>=LIMIT){s.result="Limite de saída atingido (8 milhões de caracteres)";s.cancelled=true;break;}
                }
            }finally{if(s.cancelled)kill(s);}
            if(!s.cancelled){
                if(s.local!=null)s.result="Finalizado — código "+s.local.waitFor();
                else s.result="Finalizado — confira o código de saída no TXT.";
            }else if(s.result.equals("Executando…"))s.result="Interrompido";
            String footer="\n["+s.result+"]\n";w.write(footer);s.add(footer);
        }catch(Exception e){
            s.result=s.cancelled?"Interrompido":"Erro: "+e;
            String msg="\n["+s.result+"]\n";s.add(msg);
            try(Writer w=new OutputStreamWriter(new FileOutputStream(s.file,true),StandardCharsets.UTF_8)){w.write(msg);}catch(IOException ignored){}
        }finally{
            if(s.cancelled||s.result.startsWith("Erro"))kill(s);
            s.running=false;
            ui.post(()->{if(!closed&&current==s){stopService(new Intent(this,KeepAlive.class));status.setText(s.result);refreshButtons();}});
        }
    }
    private static void kill(Session s){
        if(s.binder!=null)remoteStop(s.binder,s.id);
        Process p=s.local;
        if(p!=null){try{p.destroyForcibly();}catch(Exception ignored){}}
    }
    private void stop(){
        Session s=current;
        if(s==null||!s.running)return;
        s.cancelled=true;status.setText("Interrompendo…");stopButton.setEnabled(false);
        new Thread(()->kill(s),"terminal-stop").start();
    }
    private void refreshButtons(){
        boolean busy=current!=null&&current.running;
        runButton.setEnabled(!busy);stopButton.setEnabled(busy);
        shareButton.setEnabled(!busy&&current!=null&&current.file.isFile());
    }
    private final Runnable tick=new Runnable(){
        @Override public void run(){
            if(closed)return;
            Session s=current;
            if(s!=null){
                String display=null;
                synchronized(s){if(s.revision!=shownRevision){shownRevision=s.revision;display=s.preview.toString();}}
                if(display!=null){
                    boolean atBottom=console.getChildAt(0).getBottom()-console.getScrollY()-console.getHeight()<dp(80);
                    output.setText(display);
                    if(atBottom)console.post(()->console.fullScroll(View.FOCUS_DOWN));
                }
            }
            ui.postDelayed(this,350);
        }
    };
    private File pendingExport;
    private void exportOptions(){
        Session s=current;if(s==null||s.running||!s.file.isFile())return;
        new AlertDialog.Builder(this).setTitle("Exportar log completo")
            .setItems(new String[]{"Compartilhar TXT","Salvar TXT no dispositivo"},(d,which)->{
                if(which==0){share();return;}
                pendingExport=s.file;
                Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("text/plain")
                    .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,s.file.getName());
                startActivityForResult(save,41);
            }).show();
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request!=41)return;
        File file=pendingExport;pendingExport=null;
        if(result!=RESULT_OK||data==null||data.getData()==null||file==null)return;
        android.net.Uri dest=data.getData();
        new Thread(()->{
            try(InputStream in=new FileInputStream(file);OutputStream out=getContentResolver().openOutputStream(dest,"w")){
                if(out==null)throw new IOException("Destino não disponível");
                byte[] buf=new byte[8192];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);
                ui.post(()->Toast.makeText(this,"TXT salvo",Toast.LENGTH_SHORT).show());
            }catch(Exception e){ui.post(()->Toast.makeText(this,"Falha ao salvar: "+e.getMessage(),Toast.LENGTH_LONG).show());}
        },"export-txt").start();
    }
    private void share(){
        Session s=current;if(s==null||s.running||!s.file.isFile())return;
        android.net.Uri uri=FileProvider.getUriForFile(this,getPackageName()+".files",s.file);
        Intent send=new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_STREAM,uri)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        send.setClipData(ClipData.newRawUri("Nexus logs",uri));
        startActivity(Intent.createChooser(send,"Compartilhar log completo"));
    }
    @Override protected void onDestroy(){
        closed=true;
        Session s=current;
        if(s!=null&&s.running){s.cancelled=true;new Thread(()->kill(s)).start();}
        stopService(new Intent(this,KeepAlive.class));
        Shizuku.removeBinderReceivedListener(received);
        Shizuku.removeBinderDeadListener(dead);
        Shizuku.removeRequestPermissionResultListener(permission);
        if(binding||remote!=null){try{Shizuku.unbindUserService(args,connection,true);}catch(Exception ignored){}}
        ui.removeCallbacksAndMessages(null);
        super.onDestroy();
    }

    /** A user-authorized Shizuku user service. No exported Android component. */
    public static final class ShellService extends Binder {
        private Process active;
        private ParcelFileDescriptor activeWriter;
        private int activeId;
        public ShellService(){}
        @Override protected boolean onTransact(int code,Parcel data,Parcel reply,int flags)throws RemoteException{
            if(code==DESTROY){cancel();System.exit(0);return true;}
            if(code==INTERFACE_TRANSACTION){reply.writeString(DESCRIPTOR);return true;}
            if(code==RUN){
                data.enforceInterface(DESCRIPTOR);
                int id=data.readInt();String cmd=data.readString();
                try{
                    ParcelFileDescriptor fd=open(id,cmd);
                    reply.writeNoException();reply.writeTypedObject(fd,Parcelable.PARCELABLE_WRITE_RETURN_VALUE);
                }catch(IOException e){throw new IllegalStateException(e);}
                return true;
            }
            if(code==STOP){
                data.enforceInterface(DESCRIPTOR);
                int id=data.readInt();
                synchronized(this){if(activeId==id)cancel();}
                reply.writeNoException();return true;
            }
            return super.onTransact(code,data,reply,flags);
        }
        private synchronized void cancel(){
            Process p=active;active=null;
            ParcelFileDescriptor fd=activeWriter;activeWriter=null;
            if(fd!=null){try{fd.close();}catch(IOException ignored){}}
            if(p!=null){try{p.destroyForcibly();}catch(Exception ignored){}}
        }
        private synchronized ParcelFileDescriptor open(int id,String cmd)throws IOException{
            cancel();
            ParcelFileDescriptor[] pipe=ParcelFileDescriptor.createPipe();
            Process p=null;
            try{
                p=new ProcessBuilder("/system/bin/sh","-c",cmd).redirectErrorStream(true).start();
                p.getOutputStream().close();
            }catch(IOException e){
                if(p!=null)p.destroyForcibly();
                pipe[0].close();pipe[1].close();throw e;
            }
            active=p;activeId=id;activeWriter=pipe[1];
            final Process process=p;
            new Thread(()->{
                try(InputStream in=process.getInputStream();OutputStream out=new ParcelFileDescriptor.AutoCloseOutputStream(pipe[1])){
                    byte[] buffer=new byte[8192];int n;
                    while((n=in.read(buffer))!=-1)out.write(buffer,0,n);
                    out.write(("\n[exit "+process.waitFor()+"]\n").getBytes(StandardCharsets.UTF_8));out.flush();
                }catch(Exception ignored){}finally{
                    try{process.destroyForcibly();}catch(Exception ignored){}
                    synchronized(ShellService.this){if(active==process){active=null;activeWriter=null;}}
                }
            },"shell-pipe").start();
            return pipe[0];
        }
    }

    public static final class KeepAlive extends Service {
        @Override public IBinder onBind(Intent intent){return null;}
        @Override public int onStartCommand(Intent intent,int flags,int startId){
            NotificationManager nm=getSystemService(NotificationManager.class);
            nm.createNotificationChannel(new NotificationChannel("capture","Captura de logs",NotificationManager.IMPORTANCE_LOW));
            PendingIntent pi=PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            Notification n=new Notification.Builder(this,"capture").setSmallIcon(android.R.drawable.ic_menu_info_details)
                    .setContentTitle("Nexus Log Terminal").setContentText("Captura em andamento — toque para retornar")
                    .setOngoing(true).setContentIntent(pi).build();
            startForeground(12,n);return START_NOT_STICKY;
        }
        @Override public void onTimeout(int startId,int fgsType){stopSelf();}
    }
}
