import React, { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Upload,
  Video,
  VideoOff,
  CheckCircle2,
  AlertCircle,
  Cpu,
  Trash2,
} from 'lucide-react';
import { adminApi, parkingApi, visionApi } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function VisionPage() {
  const { user } = useAuth();
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const previewImgRef = useRef(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [parkings, setParkings] = useState([]);
  const [selectedParkingId, setSelectedParkingId] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [applying, setApplying] = useState(false);
  const [result, setResult] = useState(null);
  const [lastFile, setLastFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [drawnZones, setDrawnZones] = useState([]); // [{slot_id, bbox:[x1,y1,x2,y2]}] in natural image coords
  const [dragStart, setDragStart] = useState(null);
  const [dragCurrent, setDragCurrent] = useState(null);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    parkingApi
      .list()
      .then((items) => {
        setParkings(items);
        const withZones = items.find((p) => p.polygon_zones && p.polygon_zones.length > 0);
        if (withZones) setSelectedParkingId(withZones.id);
      })
      .catch(() => {});

    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  const startCamera = async () => {
    setErrorMsg('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraActive(true);
    } catch {
      setErrorMsg(
        'Camera access unavailable or denied. Upload any parking photo below to run YOLO detection.'
      );
    }
  };

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  };

  const runAnalysisOnFile = async (file, customZones = drawnZones) => {
    setAnalyzing(true);
    setErrorMsg('');
    setStatusMsg('');
    setLastFile(file);
    try {
      const res = await visionApi.analyzeFrame(
        file,
        customZones.length > 0 ? null : selectedParkingId || null,
        customZones.length > 0 ? customZones : null
      );
      setResult(res);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'YOLO analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleFileSelected = (file) => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    setDrawnZones([]);
    runAnalysisOnFile(file, []);
  };

  const captureFromCamera = () => {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 960;
    canvas.height = video.videoHeight || 540;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], 'camera_capture.jpg', { type: 'image/jpeg' });
        handleFileSelected(file);
      },
      'image/jpeg',
      0.92
    );
  };

  const toNaturalCoords = (clientX, clientY) => {
    const img = previewImgRef.current;
    if (!img) return null;
    const rect = img.getBoundingClientRect();
    const natW = img.naturalWidth || rect.width;
    const natH = img.naturalHeight || rect.height;
    // Scale down to maxDim 1280 to match backend preprocess_parking_image
    const maxDim = Math.max(natW, natH);
    const scale = maxDim > 1280 ? 1280 / maxDim : 1;
    const procW = natW * scale;
    const procH = natH * scale;

    const x = Math.max(0, Math.min(procW, ((clientX - rect.left) / rect.width) * procW));
    const y = Math.max(0, Math.min(procH, ((clientY - rect.top) / rect.height) * procH));
    return { x: Math.round(x), y: Math.round(y), px: clientX - rect.left, py: clientY - rect.top };
  };

  const onMouseDownBox = (e) => {
    if (!previewUrl) return;
    const pt = toNaturalCoords(e.clientX, e.clientY);
    if (pt) {
      setDragStart(pt);
      setDragCurrent(pt);
    }
  };

  const onMouseMoveBox = (e) => {
    if (!dragStart) return;
    const pt = toNaturalCoords(e.clientX, e.clientY);
    if (pt) setDragCurrent(pt);
  };

  const onMouseUpBox = () => {
    if (!dragStart || !dragCurrent) return;
    const x1 = Math.min(dragStart.x, dragCurrent.x);
    const y1 = Math.min(dragStart.y, dragCurrent.y);
    const x2 = Math.max(dragStart.x, dragCurrent.x);
    const y2 = Math.max(dragStart.y, dragCurrent.y);
    if (x2 - x1 > 16 && y2 - y1 > 16) {
      const nextZones = [
        ...drawnZones,
        { slot_id: `Bay-${drawnZones.length + 1}`, bbox: [x1, y1, x2, y2] },
      ];
      setDrawnZones(nextZones);
      if (lastFile) {
        runAnalysisOnFile(lastFile, nextZones);
      }
    }
    setDragStart(null);
    setDragCurrent(null);
  };

  const handleApplyToDatabase = async () => {
    if (!lastFile || !selectedParkingId) return;
    setApplying(true);
    setErrorMsg('');
    try {
      const res = await adminApi.cvDetect(selectedParkingId, lastFile);
      setStatusMsg(
        `Applied to database: ${res.cv_summary.available_slots} free / ${res.cv_summary.total_mapped_slots} mapped bays (Confidence ${Math.round(
          res.updated_status?.confidence || 0
        )}%).`
      );
    } catch (err) {
      setErrorMsg(
        err.response?.data?.detail ||
          'Sign in as Admin and select a bay with mapped polygon zones to publish live occupancy.'
      );
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-md bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-700">
            <Cpu className="h-3.5 w-3.5" /> Ultralytics YOLOv8s + OpenCV Slot Matcher
          </div>
          <h1
            className="mt-1 text-xl font-bold text-slate-900"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            AI Camera Parking Space Detector
          </h1>
          <p className="text-xs text-slate-600">
            Upload a street image or capture from camera, then drag rectangles over your exact parking bays to check free vs. occupied spaces.
          </p>
        </div>

        <select
          value={selectedParkingId}
          onChange={(e) => setSelectedParkingId(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800"
        >
          <option value="">Default 4-Bay Side-Lane Grid</option>
          {parkings.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} {p.polygon_zones?.length ? `(${p.polygon_zones.length} mapped slots)` : ''}
            </option>
          ))}
        </select>
      </div>

      {errorMsg && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {statusMsg && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Camera / Upload + Custom Bay Drawing */}
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900">1. Camera / Image & Draw Bays</h2>
            <div className="flex gap-2">
              {!cameraActive ? (
                <button
                  onClick={startCamera}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <Video className="h-3.5 w-3.5 text-emerald-400" /> Turn On Camera
                </button>
              ) : (
                <>
                  <button
                    onClick={captureFromCamera}
                    disabled={analyzing}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
                  >
                    <Camera className="h-3.5 w-3.5" /> Capture & Detect
                  </button>
                  <button
                    onClick={stopCamera}
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <VideoOff className="h-3.5 w-3.5" /> Stop
                  </button>
                </>
              )}
            </div>
          </div>

          {cameraActive ? (
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-950">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="max-h-[340px] w-full object-cover"
              />
            </div>
          ) : previewUrl ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-600">
                <span>Drag across the image below to mark custom parking bays ({drawnZones.length} marked)</span>
                {drawnZones.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setDrawnZones([]);
                      if (lastFile) runAnalysisOnFile(lastFile, []);
                    }}
                    className="inline-flex items-center gap-1 text-rose-600 hover:underline"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Reset bays
                  </button>
                )}
              </div>
              <div
                className="relative inline-block w-full select-none overflow-hidden rounded-xl border border-slate-300 bg-slate-950 cursor-crosshair"
                onMouseDown={onMouseDownBox}
                onMouseMove={onMouseMoveBox}
                onMouseUp={onMouseUpBox}
              >
                <img
                  ref={previewImgRef}
                  src={previewUrl}
                  alt="Parking upload preview"
                  draggable={false}
                  className="max-h-[340px] w-full object-contain"
                />
                {dragStart && dragCurrent && (
                  <div
                    className="pointer-events-none absolute border-2 border-blue-400 bg-blue-500/20"
                    style={{
                      left: Math.min(dragStart.px, dragCurrent.px),
                      top: Math.min(dragStart.py, dragCurrent.py),
                      width: Math.abs(dragCurrent.px - dragStart.px),
                      height: Math.abs(dragCurrent.py - dragStart.py),
                    }}
                  />
                )}
              </div>
            </div>
          ) : (
            <div className="flex min-h-[260px] flex-col items-center justify-center rounded-xl border border-slate-200 bg-slate-950 p-6 text-center text-slate-400">
              <Camera className="h-10 w-10 text-slate-600" />
              <p className="mt-2 text-xs">
                Turn on your camera or upload a street/parking photo below.
              </p>
            </div>
          )}

          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-semibold text-slate-700 hover:border-blue-500 hover:bg-blue-50/40">
            <Upload className="h-4 w-4 text-blue-600" />
            <span>{analyzing ? 'Running YOLOv8s model...' : 'Upload Parking Image (.jpg / .png)'}</span>
            <input
              type="file"
              accept="image/*"
              className="hidden"
              disabled={analyzing}
              onChange={(e) => handleFileSelected(e.target.files?.[0])}
            />
          </label>
        </div>

        {/* Right: Annotated YOLO Output */}
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-6">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900">2. YOLO Slot Occupancy Output</h2>
            {result && user?.role === 'ADMIN' && selectedParkingId && (
              <button
                onClick={handleApplyToDatabase}
                disabled={applying}
                className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                {applying ? 'Saving...' : 'Publish to Live Bay'}
              </button>
            )}
          </div>

          {!result ? (
            <div className="flex min-h-[260px] items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
              Capture a camera frame or upload an image to see green (FREE) and red (OCCUPIED) slot detections.
            </div>
          ) : (
            <div className="space-y-4">
              <img
                src={result.annotated_image_data_url}
                alt="Annotated YOLO parking detection"
                className="max-h-[340px] w-full rounded-xl border border-slate-200 bg-slate-950 object-contain"
              />

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="rounded-xl bg-emerald-50 p-3">
                  <p className="text-[11px] text-emerald-700">Free Slots</p>
                  <p className="text-xl font-bold text-emerald-800">{result.available_slots}</p>
                </div>
                <div className="rounded-xl bg-rose-50 p-3">
                  <p className="text-[11px] text-rose-700">Occupied Slots</p>
                  <p className="text-xl font-bold text-rose-800">{result.occupied_slots}</p>
                </div>
                <div className="rounded-xl bg-slate-100 p-3">
                  <p className="text-[11px] text-slate-600">Vehicles in Frame</p>
                  <p className="text-xl font-bold text-slate-900">{result.total_vehicles_detected}</p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {result.slots.map((s) => (
                  <span
                    key={s.slot_id}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-semibold ${
                      s.occupied
                        ? 'border-rose-200 bg-rose-50 text-rose-700'
                        : 'border-emerald-200 bg-emerald-50 text-emerald-700'
                    }`}
                  >
                    {s.slot_id}: {s.occupied ? `OCCUPIED (${s.matched_vehicle})` : 'FREE'}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
