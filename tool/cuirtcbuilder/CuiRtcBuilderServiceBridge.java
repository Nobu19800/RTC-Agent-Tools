// Compatibility bridge for the OpenRTP RTC Builder profile loader.
// It restores the IDL file path which ParamUtil currently loads only as a
// display value, then delegates template generation to the original libraries.
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;
import jp.go.aist.rtm.rtcbuilder.Generator;
import jp.go.aist.rtm.rtcbuilder.generator.*;
import jp.go.aist.rtm.rtcbuilder.generator.param.*;
import jp.go.aist.rtm.rtcbuilder.generator.param.idl.*;

class CuiRtcBuilderServiceBridge {
    public static void main(String[] args) throws Exception {
        Path output = Paths.get(args[0]).toAbsolutePath();
        ProfileHandler handler = new ProfileHandler(true);
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.java.manager.JavaCMakeGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.java.manager.JavaGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.python.manager.PythonCMakeGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.python.manager.PythonGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.processing.manager.ProcessingCMakeGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.processing.manager.ProcessingGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.lua.manager.LuaCMakeGenerateManager());
        handler.addManager(new jp.go.aist.rtm.rtcbuilder.lua.manager.LuaGenerateManager());
        GeneratorParam params = handler.restorefromXMLFile(args[1], true);
        RtcParam rtc = params.getRtcParam();
        Set<Path> directories = new LinkedHashSet<>();
        for (int i = 2; i < args.length; i++) directories.add(Paths.get(args[i]));
        for (ServicePortParam port : rtc.getServicePorts()) {
            for (ServicePortInterfaceParam iface : port.getServicePortInterfaces()) {
                String reference = iface.getIdlDispFile();
                if (reference == null || reference.isEmpty())
                    throw new IllegalArgumentException("Missing IDL for " + iface.getInterfaceType());
                Path path = Paths.get(reference).toAbsolutePath().normalize();
                if (!Files.isRegularFile(path)) throw new IllegalArgumentException("IDL not found: " + path);
                iface.setIdlFile(path.toString());
                directories.add(path.getParent());
            }
        }
        List<IdlPathParam> search = new ArrayList<>();
        List<DataTypeParam> dataTypes = new ArrayList<>();
        for (Path directory : directories) {
            search.add(new IdlPathParam(directory.toString(), false));
            try (Stream<Path> files = Files.list(directory)) {
                for (Path file : files.filter(Files::isRegularFile)
                        .filter(path -> path.getFileName().toString().toLowerCase(Locale.ROOT).endsWith(".idl"))
                        .sorted().toArray(Path[]::new)) {
                    DataTypeParam type = new DataTypeParam();
                    type.setFullPath(file.toString());
                    type.setContent(jp.go.aist.rtm.rtcbuilder.util.FileUtil.readFile(file.toString()));
                    dataTypes.add(type);
                }
            }
        }
        IDLParamConverter.extractTypeDef(dataTypes, new ArrayList<>(), new StringBuilder());
        params.getDataTypeParams().clear();
        params.getDataTypeParams().addAll(dataTypes);
        Generator generator = new Generator();
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.java.manager.JavaCMakeGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.java.manager.JavaGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.python.manager.PythonCMakeGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.python.manager.PythonGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.processing.manager.ProcessingCMakeGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.processing.manager.ProcessingGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.lua.manager.LuaCMakeGenerateManager());
        generator.addGenerateManager(new jp.go.aist.rtm.rtcbuilder.lua.manager.LuaGenerateManager());
        generator.validate(rtc);
        List<GeneratedResult> results = generator.generateTemplateCode(params, search);
        for (GeneratedResult result : results) {
            if (result.getName() == null || result.getName().isEmpty()) continue;
            Path target = output.resolve(result.getName()).normalize();
            if (!target.startsWith(output)) throw new IllegalArgumentException("Output escapes folder: " + target);
            Files.createDirectories(target.getParent());
            Files.write(target, result.getCode().getBytes(StandardCharsets.UTF_8));
        }
        for (IdlFileParam idl : rtc.getProviderIdlPathes()) copyIdl(output, Paths.get(idl.getIdlPath()));
        for (IdlFileParam idl : rtc.getConsumerIdlPathes()) copyIdl(output, Paths.get(idl.getIdlPath()));
        for (String idl : rtc.getIncludedIdls()) copyIdl(output, Paths.get(idl));
    }
    private static void copyIdl(Path output, Path source) throws Exception {
        Path target = output.resolve("idl").resolve(source.getFileName());
        Files.createDirectories(target.getParent());
        if (!source.toAbsolutePath().normalize().equals(target.toAbsolutePath().normalize()))
            Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING);
    }
}
