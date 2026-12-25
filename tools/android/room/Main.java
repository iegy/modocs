// Runs the phone's Mo Drop room on a computer, for test_room.py.
package net.iegy.modocs;
import java.io.*; import java.nio.file.*; import org.json.*;
public class Main {
  public static void main(String[] a) throws Exception {
    String pem = new String(Files.readAllBytes(Paths.get(a[0]))); File web = new File(a[1]), out = new File(a[2]); out.mkdirs();
    DropRoom room = new DropRoom("127.0.0.1", pem, new File(a[2] + "-hold"), new DropRoom.Phone() {
      public InputStream page(String n) throws IOException { return new FileInputStream(new File(web, n)); }
      public JSONObject keep(File f, String n, String s) throws Exception { Path p = out.toPath().resolve(n); Files.copy(f.toPath(), p); return new JSONObject().put("name", n).put("size", Files.size(p)).put("uri", p.toString()); }
    });
    BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
    System.out.println(room.status());
    for (String l; (l = in.readLine()) != null; ) { String[] w = l.split(" ", 2);
      if (w[0].equals("offer")) { File f = new File(w[1]); room.offer(f.getName(), new DropRoom.Source() { public InputStream open() throws IOException { return new FileInputStream(f); } public String stamp() { return f.length() + "/" + f.lastModified(); } }); }
      if (w[0].equals("allow")) room.allow(w[1], true); if (w[0].equals("refuse")) room.allow(w[1], false); if (w[0].equals("stop")) room.close();
      System.out.println(room.closed() ? "closed" : room.status()); }
  }
}
