using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Aurora 2024")]
[assembly: AssemblyDescription("Aurora 2024 — Creador de Personajes D&D 5.5e / 2024")]
[assembly: AssemblyProduct("Aurora 2024")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

namespace Aurora2024Launcher
{
    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            string appDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            string appPy = Path.Combine(appDir, "app.py");

            if (!File.Exists(appPy))
            {
                MessageBox.Show(
                    "No se encontró 'app.py' junto al ejecutable:\n" + appPy,
                    "Aurora 2024",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }

            string pythonExe = FindPythonW(appDir);
            if (string.IsNullOrEmpty(pythonExe))
            {
                MessageBox.Show(
                    "No se encontró una instalación de Python 3.10+ en este equipo.\n\n" +
                    "• Si no tienes Python instalado, usa la versión autónoma portable en 'dist\\Aurora2024\\Aurora 2024.exe'.\n" +
                    "• O instala Python 3.10+ desde python.org.",
                    "Aurora 2024 — Python requerido para lanzador ligero",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
                return 1;
            }

            List<string> quotedArgs = new List<string>();
            quotedArgs.Add("\"" + appPy + "\"");
            foreach (string a in args)
            {
                if (a.Contains(" ") || a.Contains("\""))
                    quotedArgs.Add("\"" + a.Replace("\"", "\\\"") + "\"");
                else
                    quotedArgs.Add(a);
            }

            try
            {
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = pythonExe,
                    Arguments = string.Join(" ", quotedArgs.ToArray()),
                    WorkingDirectory = appDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden
                };
                Process.Start(psi);
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Error al iniciar Aurora 2024:\n" + ex.Message,
                    "Aurora 2024",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }
        }

        static string FindPythonW(string appDir)
        {
            string[] venvPaths = new string[]
            {
                Path.Combine(appDir, ".venv", "Scripts", "pythonw.exe"),
                Path.Combine(appDir, "venv", "Scripts", "pythonw.exe")
            };
            foreach (string vp in venvPaths)
            {
                if (File.Exists(vp)) return vp;
            }

            string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string pyRoot = Path.Combine(localAppData, "Programs", "Python");
            if (Directory.Exists(pyRoot))
            {
                string[] dirs = Directory.GetDirectories(pyRoot, "Python3*");
                Array.Sort(dirs);
                Array.Reverse(dirs);
                foreach (string d in dirs)
                {
                    string candidate = Path.Combine(d, "pythonw.exe");
                    if (File.Exists(candidate)) return candidate;
                }
            }

            string winPyw = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "pyw.exe");
            if (File.Exists(winPyw)) return winPyw;

            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
            foreach (string seg in pathEnv.Split(';'))
            {
                string clean = seg.Trim();
                if (string.IsNullOrEmpty(clean) || clean.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0)
                    continue;
                try
                {
                    string p1 = Path.Combine(clean, "pythonw.exe");
                    if (File.Exists(p1) && new FileInfo(p1).Length > 0) return p1;
                    string p2 = Path.Combine(clean, "pyw.exe");
                    if (File.Exists(p2) && new FileInfo(p2).Length > 0) return p2;
                }
                catch { }
            }

            return null;
        }
    }
}
