package aibuilder;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.function.IntConsumer;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * The official portable Python for Windows, downloaded when the player asks for it. It stays in the mod's folder:
 * nothing is installed on the PC, and deleting the folder removes it.
 */
final class PortablePython {
    // To change the version: the SHA-256 is in the .sigstore file next to the archive on python.org.
    static final String VERSION = "3.14.11";
    private static final String SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964";
    private static final int SIZE = 12_663_205;
    static final String MEGABYTES = "13 MB";
    private static final String SOURCE = "https://www.python.org/ftp/python/" + VERSION + "/python-" + VERSION + "-embed-amd64.zip";

    private final Path dir;
    private volatile boolean cancelled;

    PortablePython(Path dir) {
        this.dir = dir;
    }

    /** python.org only makes it for Windows. */
    static boolean possible() {
        return File.separatorChar == '\\' && System.getProperty("os.arch").equals("amd64");
    }

    Path exe() {
        return dir.resolve("python.exe");
    }

    void begin() {
        cancelled = false;
    }

    void cancel() {
        cancelled = true;
    }

    /** @param progress gets the percentage downloaded */
    void install(IntConsumer progress) throws IOException {
        byte[] archive = download(progress);
        if (!sha256(archive).equals(SHA256)) throw new IOException("the downloaded file is damaged");
        Files.createDirectories(dir);
        Files.deleteIfExists(exe());
        byte[] program = null;
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(archive))) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (e.isDirectory()) continue;
                Path target = dir.resolve(e.getName());
                if (target.equals(exe())) {
                    program = zip.readAllBytes();
                    continue;
                }
                Files.createDirectories(target.getParent());
                Files.write(target, zip.readAllBytes());
            }
        }
        if (program == null) throw new IOException("python.exe is missing from the archive");
        Files.write(exe(), program); // last: an interrupted installation is never taken for a complete one
    }

    private byte[] download(IntConsumer progress) throws IOException {
        HttpURLConnection c = (HttpURLConnection) URI.create(SOURCE).toURL().openConnection();
        c.setConnectTimeout(15_000);
        c.setReadTimeout(30_000);
        try {
            if (c.getResponseCode() != 200) throw new IOException("python.org answered " + c.getResponseCode());
            ByteArrayOutputStream out = new ByteArrayOutputStream(SIZE);
            try (InputStream in = c.getInputStream()) {
                byte[] part = new byte[65_536];
                for (int n; (n = in.read(part)) >= 0; ) {
                    if (cancelled) throw new IOException("cancelled");
                    out.write(part, 0, n);
                    if (out.size() > SIZE) throw new IOException("the downloaded file is not the expected one");
                    progress.accept((int) (100L * out.size() / SIZE));
                }
            }
            return out.toByteArray();
        } finally {
            c.disconnect();
        }
    }

    private static String sha256(byte[] data) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e); // every Java has it
        }
    }
}
