import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;

import jdk.internal.org.objectweb.asm.*;

/**
 * Old Android versions cannot call hashCode, equals and so on through an interface that does not list them, which is how new Java
 * compilers write it. Repairs the given jars in place:
 * java --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED tools/oldandroid/ObjectCalls.java libs/*.jar
 */
public final class ObjectCalls {
    private static final Set<String> OBJECT = new HashSet<>(Arrays.asList("hashCode()I", "equals(Ljava/lang/Object;)Z", "toString()Ljava/lang/String;", "getClass()Ljava/lang/Class;"));
    private static int repaired;

    public static void main(String[] jars) throws IOException {
        for (String jar : jars) {
            repaired = 0;
            Path from = Paths.get(jar), to = Paths.get(jar + ".new");
            try (ZipInputStream in = new ZipInputStream(Files.newInputStream(from)); ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(to))) {
                for (ZipEntry e; (e = in.getNextEntry()) != null; ) {
                    byte[] bytes = in.readAllBytes();
                    if (e.getName().endsWith(".class")) bytes = repair(bytes);
                    ZipEntry entry = new ZipEntry(e.getName());
                    entry.setTime(e.getTime());
                    out.putNextEntry(entry);
                    out.write(bytes);
                    out.closeEntry();
                }
            }
            if (repaired > 0) Files.move(to, from, StandardCopyOption.REPLACE_EXISTING);
            else Files.delete(to);
            System.out.println(jar + ": " + repaired + " calls repaired");
        }
    }

    private static byte[] repair(byte[] code) {
        int before = repaired;
        ClassReader reader = new ClassReader(code);
        ClassWriter writer = new ClassWriter(reader, 0);
        reader.accept(new ClassVisitor(Opcodes.ASM8, writer) {
            @Override public MethodVisitor visitMethod(int access, String name, String type, String signature, String[] thrown) {
                return new MethodVisitor(Opcodes.ASM8, super.visitMethod(access, name, type, signature, thrown)) {
                    @Override public void visitMethodInsn(int op, String owner, String called, String calledType, boolean isInterface) {
                        // Android's own interfaces list them where needed
                        if (op == Opcodes.INVOKEINTERFACE && !owner.startsWith("java/") && !owner.startsWith("android/") && OBJECT.contains(called + calledType)) {
                            repaired++;
                            super.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "java/lang/Object", called, calledType, false);
                        } else {
                            super.visitMethodInsn(op, owner, called, calledType, isInterface);
                        }
                    }
                };
            }
        }, 0);
        return repaired == before ? code : writer.toByteArray();
    }
}
