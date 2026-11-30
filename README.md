# PestFSCIL-Edge — Cloud Sync API & Field Monitoring Web Dashboard

Real-time Web Dashboard and Offline-First Bidirectional Cloud Sync API for the **PestFSCIL-Edge** Android Application.

## Features
- **Offline-First Sync API:** Receives mobile-enrolled novel pest prototypes (`1152-D` whitened vectors + Theorem-1 calibration scales) and offline field detection logs from Android devices.
- **Bidirectional Updates:** Syncs novel species across multiple field smartphones without transferring raw images or retraining models.
- **Zero-Cost Hosting Ready:** Includes `render.yaml` and `Dockerfile` for 1-click free deployment on [Render.com](https://render.com).

## Quick Deploy on Render.com (Free)
1. Go to [Render.com](https://render.com) → **New +** → **Blueprint** (or **Web Service**).
2. Connect this GitHub repository (`pestfscil-edge-dashboard`).
3. Render automatically reads `render.yaml` (`pip install -r requirements.txt` and `uvicorn app:app --host 0.0.0.0 --port $PORT`).
4. Copy the live `https://....onrender.com` URL into the **PestFSCIL-Edge Android App → Species → Web Dashboard Cloud Sync** field and tap **Sync**.
