import RTC.*;
import _SDOPackage.NameValue;
import jp.go.aist.rtm.RTC.Manager;

/** Exercises the execution context and both data ports without opening a sketch window. */
public class ProcessingLimiterCheck {
    private static void require(boolean condition, String operation) {
        if (!condition) {
            throw new IllegalStateException(operation);
        }
    }

    static void connect(Manager manager, PortService from, PortService to) {
        String[] keys = {"dataport.interface_type", "dataport.dataflow_type",
                "dataport.subscription_type"};
        String[] values = {"corba_cdr", "push", "flush"};
        NameValue[] properties = new NameValue[keys.length];
        for (int i = 0; i < keys.length; i++) {
            var value = manager.getORB().create_any();
            value.insert_string(values[i]);
            properties[i] = new NameValue(keys[i], value);
        }
        var profile = new ConnectorProfileHolder(new ConnectorProfile(
                "processing-check", "", new PortService[]{from, to}, properties));
        require(from.connect(profile) == ReturnCode_t.RTC_OK, "connect ports");
    }

    public static void main(String[] args) {
        try {
            check();
        } catch (Exception failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static void check() throws Exception {
        Manager manager = Manager.init(new String[]{"-o", "naming.enable:NO",
                "-o", "logger.enable:NO", "-o", "corba.endpoints:127.0.0.1:0"});
        try {
            require(manager.activateManager(), "activate manager");
            manager.runManager(true);
            var sketch = new ProcessingLimiterMain();
            var factory = sketch.new ProcessingLimiter();
            var properties = new jp.go.aist.rtm.RTC.util.Properties(ProcessingLimiterMain.processinglimiter_conf);
            properties.setProperty("max_instance", "3");
            manager.registerFactory(properties, factory, factory);
            var source = (ProcessingLimiterMain.ProcessingLimiterImpl) manager.createComponent("ProcessingLimiter");
            var rtc = (ProcessingLimiterMain.ProcessingLimiterImpl) manager.createComponent("ProcessingLimiter");
            var sink = (ProcessingLimiterMain.ProcessingLimiterImpl) manager.createComponent("ProcessingLimiter");
            connect(manager, source.m_outOut.getPortRef(), rtc.m_inIn.getPortRef());
            connect(manager, rtc.m_outOut.getPortRef(), sink.m_inIn.getPortRef());
            var context = rtc.get_owned_contexts()[0];
            require(context.activate_component(rtc.getObjRef()) == ReturnCode_t.RTC_OK,
                    "activate Processing RTC");
            int[] inputs = {150, -130, 42};
            int[] expected = {100, -100, 42};
            for (int i = 0; i < inputs.length; i++) {
                source.m_out.v = new TimedLong(new Time(123, i), inputs[i]);
                require(source.m_outOut.write(), "send input");
                long deadline = System.nanoTime() + 3_000_000_000L;
                while (!sink.m_inIn.isNew() && System.nanoTime() < deadline) {
                    Thread.sleep(10);
                }
                require(sink.m_inIn.isNew() && sink.m_inIn.read(), "receive output");
                var received = sink.m_in.v;
                require(received.data == expected[i], "check output value");
                require(received.tm.sec == 123 && received.tm.nsec == i, "check timestamp");
                System.out.println(inputs[i] + " -> " + received.data);
            }
            require(context.deactivate_component(rtc.getObjRef()) == ReturnCode_t.RTC_OK,
                    "deactivate Processing RTC");
            for (var component : new ProcessingLimiterMain.ProcessingLimiterImpl[]{source, rtc, sink}) {
                require(component.get_owned_contexts()[0].stop() == ReturnCode_t.RTC_OK,
                        "stop execution context");
            }
            require(source.m_outOut.disconnect_all() == ReturnCode_t.RTC_OK, "disconnect input");
            require(rtc.m_outOut.disconnect_all() == ReturnCode_t.RTC_OK, "disconnect output");
        } finally {
            System.out.println("Ports disconnected. Stopping Manager.");
            Thread shutdown = new Thread(manager::shutdown, "processing-check-shutdown");
            shutdown.setDaemon(true);
            shutdown.start();
            shutdown.join(5000);
            require(!shutdown.isAlive(), "Manager shutdown timed out after 5 seconds");
        }
    }
}






