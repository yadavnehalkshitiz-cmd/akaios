import psutil
import subprocess
from pathlib import Path

def diag():
    print("--- Diagnostics ---")
    
    # 1. Check if processes are running
    v_found = False
    for proc in psutil.process_iter(['name', 'pid']):
        if 'voxcpm.exe' in proc.info['name'].lower():
            print(f"Found running voxcpm.exe: PID {proc.info['pid']}")
            v_found = True
    
    if not v_found:
        print("voxcpm.exe is NOT running.")
        
    # 2. Check binary existence
    bin_path = Path("voxcpm_rs/target/release/voxcpm.exe")
    if bin_path.exists():
        print(f"Release binary exists: {bin_path.absolute()}")
        print(f"Size: {bin_path.stat().st_size} bytes")
    else:
        print("Release binary MISSING.")

    # 3. Try to start it briefly and check stderr
    print("\nAttempting dry run of voxcpm.exe --help...")
    try:
        res = subprocess.run([str(bin_path), "--help"], capture_output=True, text=True, timeout=5)
        print(f"Stdout: {res.stdout[:200]}...")
        print(f"Stderr: {res.stderr[:200]}...")
    except Exception as e:
        print(f"Dry run failed: {e}")

if __name__ == "__main__":
    diag()
