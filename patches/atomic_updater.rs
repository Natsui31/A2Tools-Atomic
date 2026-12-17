// A2Tools Atomic, Linux only. The privileged helper verifies the signed
// manifest independently, and only the unprivileged process opens the file.
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::process::{Command, Stdio};
use crate::platform::UpdatePackages;

const ROOT: &str = "/var/opt/a2tools-atomic";

pub fn supported() -> bool {
    Path::new("/usr/bin/pkexec").exists()
        && Path::new(ROOT).join("deploy.py").is_file()
        && std::env::current_exe().is_ok_and(|p| p.starts_with(Path::new(ROOT).join("releases")))
}

pub fn package_url<'a>(packages: &UpdatePackages<'a>) -> &'a str {
    // Reuse the Linux RPM slot in the upstream dialog for our archive.
    packages.rpm
}

pub fn run_installer(package: &Path, _: &str, _: &str) -> Result<(), String> {
    if !supported() { return Err("Atomic installer unavailable".into()); }
    Command::new("/bin/sh")
        .arg("-c")
        .arg(r#"
            while kill -0 "$1" 2>/dev/null; do sleep 0.2; done
            /usr/bin/python3 -I "$3/deploy.py" update "$2" || echo 'Atomic update cancelled or failed' >&2
            /usr/bin/rm -f -- "$2"
            exec "$3/current/a2tools-dps-meter"
        "#)
        .arg("atomic-update").arg(std::process::id().to_string()).arg(package).arg(ROOT)
        .stdin(Stdio::null()).process_group(0).spawn()
        .map(|_| ()).map_err(|e| e.to_string())
}
