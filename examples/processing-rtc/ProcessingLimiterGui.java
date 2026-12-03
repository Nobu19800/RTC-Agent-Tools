import RTC.ReturnCode_t;
import RTC.Time;
import RTC.TimedLong;
import jp.go.aist.rtm.RTC.Manager;
import jp.go.aist.rtm.RTC.util.Properties;
import processing.core.PApplet;

/** Interactive input and output for the generated Processing RTC. */
public class ProcessingLimiterGui extends PApplet {
    private ProcessingLimiterMain.ProcessingLimiterImpl source;
    private ProcessingLimiterMain.ProcessingLimiterImpl sink;
    private String input = "150";
    private String result = "Press Enter to send";
    private boolean pending;
    private int sent;
    private int sentAt;

    public static void main(String[] args) {
        PApplet.main(ProcessingLimiterGui.class.getName());
    }

    @Override
    public void settings() {
        size(560, 300);
    }

    @Override
    public void setup() {
        surface.setTitle("Processing RTC - TimedLong Limiter");
        var manager = Manager.init(new String[]{"-o", "naming.enable:YES",
                "-o", "corba.nameservers:localhost:2809",
                "-o", "naming.formats:%n.rtc",
                "-o", "logger.enable:NO", "-o", "corba.endpoints:127.0.0.1:0"});
        if (!manager.activateManager()) {
            throw new IllegalStateException("Could not activate Manager");
        }
        manager.runManager(true);
        var sketch = new ProcessingLimiterMain();
        var factory = sketch.new ProcessingLimiter();
        var profile = new Properties(ProcessingLimiterMain.processinglimiter_conf);
        profile.setProperty("max_instance", "3");
        manager.registerFactory(profile, factory, factory);
        source = (ProcessingLimiterMain.ProcessingLimiterImpl) manager.createComponent("ProcessingLimiter");
        var limiter = (ProcessingLimiterMain.ProcessingLimiterImpl) manager.createComponent("ProcessingLimiter");
        sink = (ProcessingLimiterMain.ProcessingLimiterImpl) manager.createComponent("ProcessingLimiter");
        ProcessingLimiterCheck.connect(manager, source.m_outOut.getPortRef(), limiter.m_inIn.getPortRef());
        ProcessingLimiterCheck.connect(manager, limiter.m_outOut.getPortRef(), sink.m_inIn.getPortRef());
        if (limiter.get_owned_contexts()[0].activate_component(limiter.getObjRef()) != ReturnCode_t.RTC_OK) {
            throw new IllegalStateException("Could not activate ProcessingLimiter");
        }
        submit();
    }

    @Override
    public void draw() {
        if (pending && sink.m_inIn.isNew() && sink.m_inIn.read()) {
            result = sent + "  ->  " + sink.m_in.v.data;
            println(result);
            pending = false;
        } else if (pending && millis() - sentAt > 3000) {
            result = "No RTC output within 3 seconds";
            pending = false;
        }
        background(19, 27, 42);
        fill(245);
        textSize(27);
        text("Processing RTC", 32, 52);
        textSize(16);
        text("TimedLong input  /  Enter to send  /  C to clear", 32, 91);
        fill(41, 54, 77);
        rect(32, 110, 496, 51, 8);
        fill(255);
        textSize(25);
        text(input, 48, 145);
        fill(139, 222, 213);
        text(result, 32, 219);
        fill(210);
        textSize(15);
        text("Expected output range: -100 to 100", 32, 263);
    }

    @Override
    public void keyPressed() {
        if (key == ENTER || key == RETURN) {
            submit();
        } else if (key == 'c' || key == 'C') {
            input = "";
        } else if (key == BACKSPACE && !input.isEmpty()) {
            input = input.substring(0, input.length() - 1);
        } else if ((key >= '0' && key <= '9' && input.length() < 11)
                || (key == '-' && input.isEmpty())) {
            input += key;
        }
    }

    private void submit() {
        if (pending) {
            return;
        }
        try {
            sent = Integer.parseInt(input);
            source.m_out.v = new TimedLong(new Time(0, 0), sent);
            pending = source.m_outOut.write();
            sentAt = millis();
            result = pending ? "Waiting for RTC output..." : "RTC input write failed";
        } catch (NumberFormatException invalid) {
            result = "Enter a signed 32-bit integer";
        }
    }
}

