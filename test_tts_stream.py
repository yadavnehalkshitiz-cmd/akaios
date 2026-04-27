import requests
import wave
import io

def test_tts():
    url = "http://127.0.0.1:8000/api/tts"
    params = {"text": "Hello, testing sound engine stability."}
    
    print(f"Requesting TTS from {url}...")
    try:
        response = requests.get(url, params=params, stream=True, timeout=30)
        if response.status_code != 200:
            print(f"FAILED: {response.status_code} - {response.text}")
            return
            
        print("Receiving stream...")
        audio_data = b""
        for chunk in response.iter_content(chunk_size=16384):
            audio_data += chunk
            
        print(f"Received {len(audio_data)} bytes.")
        
        if len(audio_data) < 100:
            print("ERROR: Audio data is too short. Something is wrong.")
            return

        # Try to parse as WAV
        try:
            with wave.open(io.BytesIO(audio_data), 'rb') as wav:
                print(f"WAV Info: {wav.getnchannels()} channels, {wav.getsampwidth()} sample width, {wav.getframerate()} frame rate")
                print(f"Total Frames: {wav.getnframes()}")
        except Exception as e:
            print(f"ERROR: Could not parse as WAV: {e}")
            
    except Exception as e:
        print(f"Request failed: {e}")

if __name__ == "__main__":
    test_tts()
