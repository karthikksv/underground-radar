# Underground Radar

## 💡 Project Brief
Underground Radar is a custom DJ curation and automated mixing tool. It is designed to bridge the gap between commercial playlisting (Spotify) and professional DJ performance (high-fidelity audio manipulation). The ultimate goal is to evolve this engine into a fully autonomous "DJ AI" capable of intelligent track selection, harmonic sorting, and seamless 32-beat transitions for electronic music (Melodic/Organic House).

## 🛠️ Current State (MVP)
The application is currently in its early prototyping phase, primarily focused on track curation and metadata extraction. 

**Known Limitations & Workarounds:**
* **Spotify Authentication:** We are currently using a manual, complex workaround for the Spotify API OAuth flow. To generate the access tokens, the user must manually copy the Spotify authentication link, paste it into a browser, and manually extract the callback URL.
* **Audio Source:** Currently relying on Spotify metadata, which does not provide the raw, uncompressed audio files required for actual digital signal processing (DSP) and seamless beatmatching.

## 🚀 Roadmap (Version 2)
The immediate focus for V2 is to streamline the developer experience and upgrade the audio pipeline to support professional DJ mixing logic.

* **[ ] Seamless Spotify Auth:** Replace the manual copy-paste OAuth workaround with a seamless, automated local callback server (e.g., using Flask or FastAPI) to handle token generation and refreshing natively.
* **[ ] High-Fidelity Audio Sourcing:** Transition away from consumer streaming APIs. Explore scraping scripts for established DJ Record Pools (e.g., ZipDJ, BPM Supreme) or investigate official Beatport Streaming integration to acquire 320kbps MP3s or WAV files.
* **[ ] Core DSP Engine:** Implement the automated mixing pipeline (Music Information Retrieval via `librosa`, tempo-matching, and EQ frequency swapping) using local, DRM-free audio files. 
* **[ ] Spotify Creds:** My spotify account deatils are stored on my laptio. Anyone who wants to use it may have to use their spotify credentials 

## 💻 Tech Stack
* Python 3.10+
* (Add your specific libraries here, e.g., `Spotipy`, `librosa`, etc.)