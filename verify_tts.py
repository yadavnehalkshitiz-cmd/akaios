
import asyncio
import httpx
import wave
import io
import os

async def test_tts():
    url = "http://127.0.0.1:8743/api/tts"
    text = "Testing the audio stream restoration. One two three."
    print(f"[*] Requesting TTS for: '{text}'")
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.get(url, params={"text": text})
            if response.status_code != 200:
                print(f"[!] Error: Status {response.status_code}")
                print(response.text)
                return

            data = response.content
            print(f"[OK] Received {len(data)} bytes.")
            
            if len(data) < 100:
                print("[!] Error: Buffer too small (empty response?)")
                return

            # Try to parse as WAV
            try:
                with wave.open(io.BytesIO(data), 'rb') as wav:
                    print(f"[WAV] Channels: {wav.getnchannels()}")
                    print(f"[WAV] Sample Width: {wav.getsampwidth()}")
                    print(f"[WAV] Frame Rate: {wav.getframerate()}")
                    print(f"[WAV] Frames: {wav.getnframes()}")
                    duration = wav.getnframes() / wav.getframerate()
                    print(f"[WAV] Duration: {duration:.2f}s")
                    
                    if duration > 0.1:
                        print("[SUCCESS] Valid audio stream received!")
                    else:
                        print("[!] Error: Audio duration is 0.")
            except Exception as e:
                print(f"[!] Error parsing WAV: {e}")
                
        except Exception as e:
            print(f"[!] Request failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_tts())
