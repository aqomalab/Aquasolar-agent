using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
class DesktopLauncher {
  [STAThread]
  static void Main() {
    var root = AppDomain.CurrentDomain.BaseDirectory;
    var python = Path.Combine(root, ".venv", "Scripts", "pythonw.exe");
    if (!File.Exists(python)) { MessageBox.Show("Python environment missing. See LOCAL-SETUP.txt.", "AquaSolar"); return; }
    try {
      Process.Start(new ProcessStartInfo(python, "\"" + Path.Combine(root, "desktop.py") + "\"") {
        WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true
      });
    } catch (Exception e) { MessageBox.Show(e.Message, "AquaSolar startup"); }
  }
}
