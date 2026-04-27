import requests
import wave
import io
import sys

def test_stream():
    url = "http://127.0.0.1:8743/api/tts"
    params = {"text": "Audio restoration test complete. Streaming protocol is now stable.", "language": "en"}
    
    print(f"[*] Testing stream from {url}...")
    try:
        with requests.get(url, params=params, stream=True, timeout=120) as r:
            r.raise_for_status()
            print("[*] Response headers:", r.headers)
            
            # Read first few bytes to check if it's a valid WAV
            content = r.content
            print(f"[*] Received {len(content)} bytes.")
            
            if len(content) < 44:
                print("[!] Error: Received data is too small to be a WAV file.")
                return
            
            # Try to parse with wave module
            try:
                with wave.open(io.BytesIO(content), "rb") as wav:
                    print(f"[OK] WAV valid: {wav.getnchannels()} channels, {wav.getsampwidth()} sample width, {wav.getframerate()} frame rate.")
                    print(f"[OK] Duration: {wav.getnframes() / wav.getframerate():.2f} seconds.")
            except Exception as e:
                print(f"[!] WAV parsing error: {e}")
                # Save it for manual inspection
                with open("failed_audio.wav", "wb") as f:
                    f.write(content)
                print("[!] Saved raw content to failed_audio.wav for analysis.")
                
    except Exception as e:
        print(f"[!] Request failed: {e}")

if __name__ == "__main__":
    test_stream()
