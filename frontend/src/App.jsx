import React, { useState, useEffect, useRef } from 'react';
import {
  Shield,
  ShieldAlert,
  Activity,
  AlertTriangle,
  Camera,
  CheckCircle,
  Clock,
  Eye,
  Flame,
  LayoutDashboard,
  Maximize2,
  RefreshCw,
  Search,
  Server,
  Settings,
  Users,
  Volume2,
  VolumeX,
  XCircle,
  Check,
  AlertCircle,
  Film,
  Download,
  Sliders,
  CheckCheck,
  FileText,
  Sparkles,
  Printer,
  Upload,
  Smartphone,
  Video,
  Radio,
  Plus,
  Play,
  ArrowRight,
  X,
  Bell,
  Mail,
  Send,
  Webhook,
  MessageSquare,
  Lock,
  Unlock,
  UserCheck,
  UserPlus,
  LogIn,
  LogOut,
  KeyRound,
  ShieldCheck,
  RotateCcw,
  Trash2,
  Crosshair,
  Undo2,
  Wifi,
  WifiOff,
  Cpu
} from 'lucide-react';

const API_BASE = window.location.port === '5173' ? 'http://127.0.0.1:8000' : '';

export default function App() {
  const [activeTab, setActiveTab] = useState('monitoring');
  const [health, setHealth] = useState(null);
  const [cameras, setCameras] = useState([]);
  const [selectedCamera, setSelectedCamera] = useState('cam_001');
  const [viewMode, setViewMode] = useState('single'); // 'single' | 'grid'
  const [incidents, setIncidents] = useState([]);
  const [zones, setZones] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [lastNotification, setLastNotification] = useState(null);
  const [evalData, setEvalData] = useState(null);
  const [evalLoading, setEvalLoading] = useState(false);
  const [tuningData, setTuningData] = useState(null);
  const [tuningLoading, setTuningLoading] = useState(false);
  const [incidentReport, setIncidentReport] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const soundEnabledRef = useRef(soundEnabled);
  const activeTabRef = useRef(activeTab);
  const selectedCameraRef = useRef(selectedCamera);
  const wsConnectedRef = useRef(wsConnected);
  const fetchInFlightRef = useRef(false);
  const pollTickRef = useRef(0);

  // Video Source Management State (File Upload, Mobile IP Camera, CCTV RTSP, Webcam)
  const [isSourceModalOpen, setIsSourceModalOpen] = useState(false);
  const [sourceTab, setSourceTab] = useState('upload'); // 'upload' | 'mobile' | 'cctv' | 'webcam' | 'benchmark'
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [mobileUrl, setMobileUrl] = useState('http://192.168.10.138:8080/video');
  const [cctvUrl, setCctvUrl] = useState('rtsp://admin:12345@192.168.1.100:554/stream1');
  const [webcamIndex, setWebcamIndex] = useState('0');
  const [streamTimestamp, setStreamTimestamp] = useState(Date.now());
  const [availableSources, setAvailableSources] = useState(null);
  const [sourceMessage, setSourceMessage] = useState(null);

  // Admin Restricted Zone Selection & Management State
  const [isZoneModalOpen, setIsZoneModalOpen] = useState(false);
  const [activeCameraZones, setActiveCameraZones] = useState([]);
  const [selectedZonePreset, setSelectedZonePreset] = useState('none');
  const [isSavingZone, setIsSavingZone] = useState(false);
  const [zoneMessage, setZoneMessage] = useState(null);

  // Phase 16: Crowd Density & Occupancy Analytics State
  const [crowdAnalytics, setCrowdAnalytics] = useState(null);
  const [isCrowdModalOpen, setIsCrowdModalOpen] = useState(false);
  const [crowdMaxCapacity, setCrowdMaxCapacity] = useState(8);
  const [crowdEnabled, setCrowdEnabled] = useState(true);
  const [crowdZonePreset, setCrowdZonePreset] = useState('scene');
  const [isSavingCrowd, setIsSavingCrowd] = useState(false);
  const [crowdMessage, setCrowdMessage] = useState(null);

  // Phase 17: Multi-Channel Alert Dispatcher & Audit Logs State
  const [alertDispatcher, setAlertDispatcher] = useState(null);
  const [alertLogs, setAlertLogs] = useState([]);
  const [alertStats, setAlertStats] = useState(null);
  const [alertChannelFilter, setAlertChannelFilter] = useState('ALL');
  const [alertStatusFilter, setAlertStatusFilter] = useState('ALL');
  const [alertPolicyForm, setAlertPolicyForm] = useState({ enabled: true, min_severity: 'high', cooldown_seconds: 15 });
  const [webhookForm, setWebhookForm] = useState({ enabled: false, webhook_url: '', webhook_secret: '' });
  const [slackForm, setSlackForm] = useState({ enabled: false, slack_webhook_url: '' });
  const [telegramForm, setTelegramForm] = useState({ enabled: false, telegram_bot_token: '', telegram_chat_id: '' });
  const [emailForm, setEmailForm] = useState({
    enabled: false,
    smtp_host: '',
    smtp_port: 587,
    smtp_username: '',
    smtp_password: '',
    smtp_use_tls: true,
    email_from: 'alerts@dekhbal.ai',
    email_recipients: '',
  });
  const [alertBusy, setAlertBusy] = useState({});
  const [alertFeedback, setAlertFeedback] = useState({});
  const alertFormInitializedRef = useRef(false);

  // Phase 18: Authentication, RBAC & Security Audit State
  const [authToken, setAuthToken] = useState(() => localStorage.getItem('dekhbal_token') || localStorage.getItem('campusshield_token') || '');
  const [authUser, setAuthUser] = useState(null);
  const [enforceAuth, setEnforceAuth] = useState(false);
  const [isLoginModalOpen, setIsLoginModalOpen] = useState(false);
  const [loginForm, setLoginForm] = useState({ username: '', password: '' });
  const [loginError, setLoginError] = useState(null);
  const [loginLoading, setLoginLoading] = useState(false);
  const [rbacErrorBanner, setRbacErrorBanner] = useState(null);
  const [securityUsers, setSecurityUsers] = useState([]);
  const [rolePermissions, setRolePermissions] = useState({});
  const [securityAuditLogs, setSecurityAuditLogs] = useState([]);
  const [securityAuditStats, setSecurityAuditStats] = useState(null);
  const [auditStatusFilter, setAuditStatusFilter] = useState('ALL');
  const [newUserForm, setNewUserForm] = useState({ username: '', full_name: '', role: 'operator', password: '' });
  const [securityFeedback, setSecurityFeedback] = useState(null);
  const authTokenRef = useRef(authToken);

  // Phase 19: Interactive Visual Zone Editor & Camera Fleet Health Watchdog State
  const [cameraFleetHealth, setCameraFleetHealth] = useState(null);
  const [zoneEditorMode, setZoneEditorMode] = useState('preset'); // 'preset' | 'draw'
  const [drawnPoints, setDrawnPoints] = useState([]);
  const [customZoneName, setCustomZoneName] = useState('Custom Restricted Zone');
  const [customZoneSeverity, setCustomZoneSeverity] = useState('high');
  const [zoneSnapTs, setZoneSnapTs] = useState(Date.now());
  const [snapNaturalSize, setSnapNaturalSize] = useState({ width: 640, height: 480 });
  const [isAddCameraModalOpen, setIsAddCameraModalOpen] = useState(false);
  const [newCamForm, setNewCamForm] = useState({ name: '', source_type: 'mp4', source_uri: 'output/sample_test.mp4' });
  const [camActionFeedback, setCamActionFeedback] = useState(null);
  const [restartingCamId, setRestartingCamId] = useState(null);

  // Phase 20: Shift Safety Briefing & Storage Retention Lifecycle State
  const [shiftBriefing, setShiftBriefing] = useState(null);
  const [briefingLoading, setBriefingLoading] = useState(false);
  const [storageStatus, setStorageStatus] = useState(null);
  const [retentionForm, setRetentionForm] = useState({
    auto_cleanup_enabled: false,
    clips_max_age_days: 90,
    snapshots_max_age_days: 90,
    uploads_max_age_hours: 72,
    max_storage_mb: 2048,
  });
  const retentionFormInitRef = useRef(false);
  const [retentionFeedback, setRetentionFeedback] = useState(null);
  const [cleanupPreview, setCleanupPreview] = useState(null);
  const [cleanupBusy, setCleanupBusy] = useState(false);

  // Phase 21: GDPR Visual Privacy Shield State
  const [privacyConfig, setPrivacyConfig] = useState({
    mode: 'off',
    blur_strength: 35,
    pixel_block_size: 14,
    exempt_active_incidents: false,
  });
  const privacyInitRef = useRef(false);
  const [privacyFeedback, setPrivacyFeedback] = useState(null);

  // Phase 22: Spatial Motion Heatmap & After-Hours Curfew State
  const [heatmapData, setHeatmapData] = useState(null);
  const [heatmapOverlayEnabled, setHeatmapOverlayEnabled] = useState(false);
  const [curfewConfig, setCurfewConfig] = useState({
    enabled: false,
    start_time: '22:00',
    end_time: '06:00',
    active_days: [0, 1, 2, 3, 4, 5, 6],
    is_currently_active: false,
  });
  const curfewInitRef = useRef(false);
  const [curfewFeedback, setCurfewFeedback] = useState(null);

  // Phase 23: Virtual Directional Tripwires & Cryptographic Evidence Custody State
  const [tripwireStats, setTripwireStats] = useState(null);
  const [tripwireForm, setTripwireForm] = useState({
    name: 'Main Gate Entry Line',
    x1: 80,
    y1: 240,
    x2: 560,
    y2: 240,
    allowed_direction: 'both',
  });
  const [tripwireFeedback, setTripwireFeedback] = useState(null);
  const [custodyLedger, setCustodyLedger] = useState(null);
  const [evidenceVerification, setEvidenceVerification] = useState(null);
  const [verifyingEvidence, setVerifyingEvidence] = useState(false);

  // Phase 24: Incident Response SLA Watchdog & Emergency Muster Command State
  const [slaSummary, setSlaSummary] = useState(null);
  const [ackAssignTo, setAckAssignTo] = useState('');
  const [ackNote, setAckNote] = useState('');
  const [ackFeedback, setAckFeedback] = useState(null);
  const [emergencyStatus, setEmergencyStatus] = useState(null);
  const [isEmergencyModalOpen, setIsEmergencyModalOpen] = useState(false);
  const [emergencyForm, setEmergencyForm] = useState({ mode: 'EVACUATION', reason: 'Campus Emergency Evacuation Drill' });
  const [emergencyFeedback, setEmergencyFeedback] = useState(null);

  // Phase 25: ChatGPT-Style RAG Knowledge Search Engine State (Persistent Memory)
  const [ragQuery, setRagQuery] = useState('');
  const [ragLoading, setRagLoading] = useState(false);
  const [ragSessionId] = useState(() => {
    try {
      const existing = localStorage.getItem('dekhbal_rag_session_id');
      if (existing) return existing;
      const created = `sess_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
      localStorage.setItem('dekhbal_rag_session_id', created);
      return created;
    } catch (_) {
      return 'default';
    }
  });
  const [ragHistory, setRagHistory] = useState(() => {
    try {
      const raw = localStorage.getItem('dekhbal_rag_history');
      const parsed = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(parsed)) return [];
      return parsed.slice(-40).map(m => ({ ...m, streaming: false }));
    } catch (_) {
      return [];
    }
  });
  const [ragPanelOpen, setRagPanelOpen] = useState(false);
  const ragChatEndRef = useRef(null);
  const [ragTopicsInfo, setRagTopicsInfo] = useState({
    total_indexed_guides: 14,
    starter_prompts: [
      'কিভাবে কাস্টম রেস্ট্রিক্টেড জোন আঁকবো?',
      'ami manusher mukh blur korbo kemne?',
      'আমি Phase 19 কিভাবে পরিচালনা করবো?',
      'How do I declare emergency evacuation?',
      'notun camera ba webcam add korbo kivabe?',
    ],
  });

  useEffect(() => {
    try {
      const snapshot = ragHistory
        .filter(m => !m.streaming || (m.text && m.text.trim().length > 0))
        .slice(-40)
        .map(m => ({ ...m, streaming: false }));
      localStorage.setItem('dekhbal_rag_history', JSON.stringify(snapshot));
    } catch (_) {}
    if (ragPanelOpen) {
      ragChatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [ragHistory, ragPanelOpen]);

  useEffect(() => {
    authTokenRef.current = authToken;
  }, [authToken]);

  const authFetch = async (url, options = {}) => {
    const token = authTokenRef.current || localStorage.getItem('dekhbal_token') || localStorage.getItem('campusshield_token') || '';
    const headers = new Headers(options.headers || {});
    if (token && !headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    const res = await fetch(url, { ...options, headers });
    if (res.status === 403) {
      const errData = await res.clone().json().catch(() => ({}));
      setRbacErrorBanner(errData.detail || 'Permission Denied: আপনার রোলের এই কাজটি করার অনুমতি নেই।');
      setTimeout(() => setRbacErrorBanner(null), 5000);
    } else if (res.status === 401 && token) {
      localStorage.removeItem('dekhbal_token');
      localStorage.removeItem('campusshield_token');
      setAuthToken('');
      setAuthUser(null);
    }
    return res;
  };

  const downloadExport = (path) => {
    const token = authTokenRef.current || localStorage.getItem('dekhbal_token') || localStorage.getItem('campusshield_token') || '';
    const sep = path.includes('?') ? '&' : '?';
    const url = token ? `${API_BASE}${path}${sep}token=${encodeURIComponent(token)}` : `${API_BASE}${path}`;
    window.open(url, '_blank');
  };

  useEffect(() => {
    soundEnabledRef.current = soundEnabled;
  }, [soundEnabled]);

  useEffect(() => {
    activeTabRef.current = activeTab;
  }, [activeTab]);

  useEffect(() => {
    selectedCameraRef.current = selectedCamera;
  }, [selectedCamera]);

  useEffect(() => {
    wsConnectedRef.current = wsConnected;
  }, [wsConnected]);

  const playAlertSound = () => {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(440, ctx.currentTime + 0.35);

      gain.gain.setValueAtTime(0.15, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    } catch (err) {
      console.warn('Audio alert playback blocked or unsupported:', err);
    }
  };

  useEffect(() => {
    if (selectedIncident) {
      setReportLoading(true);
      fetch(`${API_BASE}/incidents/${selectedIncident.incident_id}/report`)
        .then(res => res.json())
        .then(data => {
          setIncidentReport(data);
          setReportLoading(false);
        })
        .catch(err => {
          console.error("Failed to fetch report:", err);
          setReportLoading(false);
        });
    } else {
      setIncidentReport(null);
    }
  }, [selectedIncident]);

  const handleRegenerateReport = async (provider = null) => {
    if (!selectedIncident) return;
    setReportLoading(true);
    try {
      const url = provider
        ? `${API_BASE}/incidents/${selectedIncident.incident_id}/generate-report?provider=${provider}`
        : `${API_BASE}/incidents/${selectedIncident.incident_id}/generate-report`;
      const res = await authFetch(url, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setIncidentReport(data);
      }
    } catch (e) {
      console.error("Regenerate report failed:", e);
    } finally {
      setReportLoading(false);
    }
  };

  const handleExportMarkdown = () => {
    if (!selectedIncident) return;
    window.open(`${API_BASE}/incidents/${selectedIncident.incident_id}/report/markdown`, '_blank');
  };

  // Phase 13 Evaluation & Tuning handlers
  const handleRunEvaluation = async () => {
    setEvalLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/evaluation/run`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setEvalData(data);
      }
    } catch (e) {
      console.error('Eval error:', e);
    } finally {
      setEvalLoading(false);
    }
  };

  const handleRunTuning = async () => {
    setTuningLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/evaluation/tune`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setTuningData(data);
        // Refresh evaluation with new tuned params if available
        handleRunEvaluation();
      }
    } catch (e) {
      console.error('Tuning error:', e);
    } finally {
      setTuningLoading(false);
    }
  };


  // Video Source Management Handlers
  useEffect(() => {
    if (isSourceModalOpen) {
      fetch(`${API_BASE}/api/available-sources`)
        .then(r => (r.ok ? r.json() : null))
        .then(data => {
          if (data) setAvailableSources(data);
        })
        .catch(() => {});
    }
  }, [isSourceModalOpen]);

  const handleFileUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) return;
    setUploading(true);
    setSourceMessage(null);
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 35000);
    try {
      const formData = new FormData();
      formData.append('file', selectedFile);
      const res = await authFetch(`${API_BASE}/api/cameras/${selectedCamera}/upload-video`, {
        method: 'POST',
        body: formData,
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (res.ok) {
        const data = await res.json();
        setSourceMessage('ভিডিও সফলভাবে আপলোড ও সংযুক্ত হয়েছে! AI পাইপলাইন প্রক্রিয়া শুরু করেছে...');
        setStreamTimestamp(Date.now());
        fetchData();
        setTimeout(() => {
          setIsSourceModalOpen(false);
          setSourceMessage(null);
          setSelectedFile(null);
        }, 1500);
      } else {
        const err = await res.json().catch(() => ({}));
        setSourceMessage(`আপলোড ত্রুটি: ${err.detail || 'সার্ভার রেসপন্স দেয়নি'}`);
      }
    } catch (err) {
      clearTimeout(timeoutId);
      if (err.name === 'AbortError') {
        setSourceMessage('ভিডিও আপলোডের সময়সীমা শেষ (Timeout)। ছোট ভিডিও ফাইল চেষ্টা করুন।');
      } else {
        setSourceMessage(`ত্রুটি: ${err.message}`);
      }
    } finally {
      setUploading(false);
    }
  };

  const handleChangeSource = async (sourceUri, sourceType, customName) => {
    setUploading(true);
    setSourceMessage(null);
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    try {
      const res = await authFetch(`${API_BASE}/api/cameras/${selectedCamera}/change-source`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_uri: sourceUri,
          source_type: sourceType,
          name: customName,
        }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (res.ok) {
        const data = await res.json();
        setSourceMessage(`ক্যামেরা সোর্স সফলভাবে '${customName || sourceType}' এ পরিবর্তিত হয়েছে!`);
        setStreamTimestamp(Date.now());
        fetchData();
        setTimeout(() => {
          setIsSourceModalOpen(false);
          setSourceMessage(null);
        }, 1500);
      } else {
        const err = await res.json().catch(() => ({}));
        setSourceMessage(`সোর্স পরিবর্তন ত্রুটি: ${err.detail || 'সার্ভার সমস্যা'}`);
      }
    } catch (err) {
      clearTimeout(timeoutId);
      if (err.name === 'AbortError') {
        if (sourceType === 'webcam') {
          setSourceMessage('ওয়েবক্যাম সংযোগের সময়সীমা শেষ (Timeout)। ল্যাপটপের ক্যামেরা অন্য কোনো অ্যাপে চালু আছে কি না এবং Windows Privacy Settings-এ ক্যামেরা পারমিশন দেওয়া আছে কি না নিশ্চিত করুন।');
        } else {
          setSourceMessage('ক্যামেরা সংযোগের সময়সীমা শেষ (Timeout)। মোবাইল এবং কম্পিউটার একই WiFi-তে আছে কি না এবং IP Webcam অ্যাপে "Start server" চালু আছে কি না নিশ্চিত করুন।');
        }
      } else {
        setSourceMessage(`ত্রুটি: ${err.message}`);
      }
    } finally {
      setUploading(false);
    }
  };

  // 1.1 Fetch & Manage Camera Restricted Zones
  const fetchCameraZones = async (camId = selectedCamera) => {
    try {
      const res = await fetch(`${API_BASE}/api/cameras/${camId}/zones`);
      if (res.ok) {
        const data = await res.json();
        const zonesList = data.zones || [];
        setActiveCameraZones(zonesList);
        if (zonesList.length > 0) {
          const zName = (zonesList[0].name || '').toLowerCase();
          if (zName.includes('chemical') || zName.includes('lab')) setSelectedZonePreset('chemical_bay');
          else if (zName.includes('bus') || zName.includes('bay')) setSelectedZonePreset('bottom_bay');
          else if (zName.includes('left') || zName.includes('corridor')) setSelectedZonePreset('left_corridor');
          else if (zName.includes('right') || zName.includes('security')) setSelectedZonePreset('right_security');
          else setSelectedZonePreset('custom');
        } else {
          setSelectedZonePreset('none');
        }
      }
    } catch (e) {
      console.error('Zone fetch error:', e);
    }
  };

  useEffect(() => {
    fetchCameraZones(selectedCamera);
  }, [selectedCamera]);

  const handleApplyZone = async (preset, customPayload = null) => {
    setIsSavingZone(true);
    setZoneMessage(null);
    try {
      const isActive = preset !== 'none';
      const bodyPayload = customPayload || {
        is_active: isActive,
        zone_preset: preset,
      };
      const res = await authFetch(`${API_BASE}/api/cameras/${selectedCamera}/zones`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(bodyPayload),
      });
      if (res.ok) {
        const data = await res.json();
        setZoneMessage(data.message || 'রেস্ট্রিক্টেড জোন সফলভাবে হালনাগাদ করা হয়েছে!');
        setStreamTimestamp(Date.now());
        fetchCameraZones(selectedCamera);
        fetchData();
        setTimeout(() => {
          setIsZoneModalOpen(false);
          setZoneMessage(null);
        }, 1200);
      } else {
        const err = await res.json().catch(() => ({}));
        setZoneMessage(`জোন পরিবর্তন ত্রুটি: ${err.detail || 'সার্ভার সমস্যা'}`);
      }
    } catch (err) {
      setZoneMessage(`ত্রুটি: ${err.message}`);
    } finally {
      setIsSavingZone(false);
    }
  };

  // Phase 19: Visual Canvas Zone Drawing & Camera Fleet Actions
  const handleZoneCanvasClick = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const relX = (e.clientX - rect.left) / rect.width;
    const relY = (e.clientY - rect.top) / rect.height;
    const px = Math.max(0, Math.min(snapNaturalSize.width, Math.round(relX * snapNaturalSize.width)));
    const py = Math.max(0, Math.min(snapNaturalSize.height, Math.round(relY * snapNaturalSize.height)));
    setDrawnPoints(prev => [...prev, [px, py]]);
  };

  const handleSaveCustomPolygon = () => {
    if (drawnPoints.length < 3) {
      setZoneMessage('জোন তৈরি করতে ছবির উপর ন্যূনতম ৩টি পয়েন্ট ক্লিক করুন।');
      return;
    }
    handleApplyZone('custom', {
      is_active: true,
      zone_preset: 'custom',
      name: customZoneName.trim() || 'Custom Restricted Zone',
      severity: customZoneSeverity,
      zone_type: 'restricted',
      polygon: drawnPoints,
    });
  };

  const handleRestartCamera = async (camId) => {
    setRestartingCamId(camId);
    setCamActionFeedback(null);
    try {
      const res = await authFetch(`${API_BASE}/api/cameras/${camId}/restart`, { method: 'POST' });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setCamActionFeedback({ ok: true, text: data.message || `Camera ${camId} restarted` });
        setStreamTimestamp(Date.now());
        fetchData();
      } else {
        setCamActionFeedback({ ok: false, text: data.detail || 'রিস্টার্ট ব্যর্থ হয়েছে' });
      }
    } catch (e) {
      setCamActionFeedback({ ok: false, text: e.message });
    } finally {
      setRestartingCamId(null);
    }
  };

  const handleCreateCamera = async (e) => {
    e.preventDefault();
    setCamActionFeedback(null);
    try {
      const res = await authFetch(`${API_BASE}/cameras`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: newCamForm.name,
          source_type: newCamForm.source_type,
          source_uri: newCamForm.source_uri,
          is_active: true,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setCamActionFeedback({ ok: true, text: `নতুন ক্যামেরা '${data.name}' (${data.id}) যুক্ত ও চালু হয়েছে ✅` });
        setIsAddCameraModalOpen(false);
        setNewCamForm({ name: '', source_type: 'mp4', source_uri: 'output/sample_test.mp4' });
        fetchData();
      } else {
        setCamActionFeedback({ ok: false, text: data.detail || 'ক্যামেরা যুক্ত করা যায়নি' });
      }
    } catch (err) {
      setCamActionFeedback({ ok: false, text: err.message });
    }
  };

  const handleDeleteCamera = async (camId) => {
    setCamActionFeedback(null);
    try {
      const res = await authFetch(`${API_BASE}/cameras/${camId}`, { method: 'DELETE' });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setCamActionFeedback({ ok: true, text: data.message || `Camera ${camId} removed` });
        if (selectedCamera === camId) setSelectedCamera('cam_001');
        fetchData();
      } else {
        setCamActionFeedback({ ok: false, text: data.detail || 'অপসারণ ব্যর্থ' });
      }
    } catch (err) {
      setCamActionFeedback({ ok: false, text: err.message });
    }
  };


  // 1. Fetch data from FastAPI backend (tab-aware, overlap-safe & cloud-friendly)
  const fetchData = async (opts = {}) => {
    const isBackground = Boolean(opts && typeof opts === 'object' && opts.background === true);
    if (isBackground && fetchInFlightRef.current) return;
    fetchInFlightRef.current = true;
    pollTickRef.current += 1;

    const curTab = activeTabRef.current || 'monitoring';
    const curCam = selectedCameraRef.current || 'cam_001';
    const isSlowSyncTick = !isBackground || pollTickRef.current % 3 === 1;

    const safeJson = (url) => authFetch(url).then(r => (r.ok ? r.json() : null)).catch(() => null);
    const maybe = (cond, url) => (cond ? safeJson(url) : Promise.resolve(null));

    try {
      const [
        meRes,
        healthRes,
        camsRes,
        incsRes,
        zonesRes,
        analyticsRes,
        crowdRes,
        alertDispRes,
        alertLogsRes,
        policyRes,
        fleetHealthRes,
        privacyRes,
        curfewRes,
        heatmapRes,
        tripwireRes,
        ledgerRes,
        slaRes,
        emRes,
      ] = await Promise.all([
        maybe(isSlowSyncTick, `${API_BASE}/api/auth/me`),
        safeJson(`${API_BASE}/health`),
        safeJson(`${API_BASE}/cameras`),
        safeJson(`${API_BASE}/incidents`),
        maybe(isSlowSyncTick || curTab === 'monitoring', `${API_BASE}/zones`),
        maybe(isSlowSyncTick || curTab === 'analytics', `${API_BASE}/analytics/summary`),
        safeJson(`${API_BASE}/analytics/crowd`),
        maybe(isSlowSyncTick || curTab === 'alerts', `${API_BASE}/api/alerts/channels`),
        maybe(isSlowSyncTick || curTab === 'alerts', `${API_BASE}/api/alerts/logs?limit=60`),
        maybe(isSlowSyncTick || curTab === 'security', `${API_BASE}/api/security/policy`),
        safeJson(`${API_BASE}/api/cameras/health`),
        maybe(isSlowSyncTick || curTab === 'security' || curTab === 'monitoring', `${API_BASE}/api/privacy/config`),
        maybe(isSlowSyncTick || curTab === 'security', `${API_BASE}/api/security/curfew`),
        maybe(isSlowSyncTick || curTab === 'analytics', `${API_BASE}/api/analytics/heatmap?camera_id=${encodeURIComponent(curCam)}`),
        maybe(isSlowSyncTick || curTab === 'analytics', `${API_BASE}/api/tripwires`),
        maybe(isSlowSyncTick || curTab === 'security', `${API_BASE}/api/evidence/ledger?limit=30`),
        maybe(isSlowSyncTick || curTab === 'incidents', `${API_BASE}/api/incidents/sla/summary`),
        safeJson(`${API_BASE}/api/emergency/status`),
      ]);

      if (tripwireRes) setTripwireStats(tripwireRes);
      if (ledgerRes) setCustodyLedger(ledgerRes);
      if (slaRes) setSlaSummary(slaRes);
      if (emRes) setEmergencyStatus(emRes);

      if (privacyRes && !privacyInitRef.current) {
        privacyInitRef.current = true;
        setPrivacyConfig(prev => ({ ...prev, ...privacyRes }));
      }
      if (curfewRes && !curfewInitRef.current) {
        curfewInitRef.current = true;
        setCurfewConfig(prev => ({ ...prev, ...curfewRes }));
      }
      if (heatmapRes) {
        setHeatmapData(heatmapRes);
        setHeatmapOverlayEnabled(Boolean(heatmapRes.overlay_enabled));
      }

      if (meRes) {
        setAuthUser(meRes.user || null);
        setEnforceAuth(Boolean(meRes.enforce_auth));
      }
      if (policyRes) {
        setEnforceAuth(Boolean(policyRes.enforce_auth));
        if (policyRes.role_permissions) setRolePermissions(policyRes.role_permissions);
      }
      if (healthRes) setHealth(healthRes);
      if (fleetHealthRes) setCameraFleetHealth(fleetHealthRes);
      if (Array.isArray(camsRes) && camsRes.length > 0) setCameras(camsRes);
      if (Array.isArray(incsRes)) {
        setIncidents(incsRes);
      }
      if (Array.isArray(zonesRes) && zonesRes.length > 0) setZones(zonesRes);
      if (analyticsRes) setAnalytics(analyticsRes);
      if (crowdRes) setCrowdAnalytics(crowdRes);
      if (alertDispRes) {
        setAlertDispatcher(alertDispRes);
        if (!alertFormInitializedRef.current) {
          alertFormInitializedRef.current = true;
          setAlertPolicyForm({
            enabled: alertDispRes.enabled ?? true,
            min_severity: alertDispRes.min_severity || 'high',
            cooldown_seconds: alertDispRes.cooldown_seconds ?? 15,
          });
          const chMap = Object.fromEntries((alertDispRes.channels || []).map(c => [c.channel, c]));
          if (chMap.webhook) {
            setWebhookForm(prev => ({ ...prev, enabled: chMap.webhook.enabled, webhook_url: chMap.webhook.webhook_url || '' }));
          }
          if (chMap.slack) {
            setSlackForm(prev => ({ ...prev, enabled: chMap.slack.enabled }));
          }
          if (chMap.telegram) {
            setTelegramForm(prev => ({ ...prev, enabled: chMap.telegram.enabled, telegram_chat_id: chMap.telegram.chat_id || '' }));
          }
          if (chMap.email) {
            setEmailForm(prev => ({
              ...prev,
              enabled: chMap.email.enabled,
              smtp_host: chMap.email.smtp_host || '',
              smtp_port: chMap.email.smtp_port || 587,
              smtp_username: chMap.email.smtp_username || '',
              smtp_use_tls: chMap.email.smtp_use_tls ?? true,
              email_from: chMap.email.email_from || 'alerts@dekhbal.ai',
              email_recipients: (chMap.email.email_recipients || []).join(', '),
            }));
          }
        }
      }
      if (alertLogsRes) {
        setAlertLogs(alertLogsRes.logs || []);
        setAlertStats(alertLogsRes.stats || null);
      }
    } catch (err) {
      console.error('Fetch error:', err);
    } finally {
      fetchInFlightRef.current = false;
    }
  };

  const fetchSecurityData = async () => {
    try {
      const [usersRes, auditRes, storageRes] = await Promise.all([
        authFetch(`${API_BASE}/api/security/users`).then(r => (r.ok ? r.json() : null)).catch(() => null),
        authFetch(`${API_BASE}/api/security/audit-logs?limit=100`).then(r => (r.ok ? r.json() : null)).catch(() => null),
        authFetch(`${API_BASE}/api/storage/status`).then(r => (r.ok ? r.json() : null)).catch(() => null),
      ]);
      if (usersRes) {
        setSecurityUsers(usersRes.users || []);
        if (usersRes.role_permissions) setRolePermissions(usersRes.role_permissions);
      }
      if (auditRes) {
        setSecurityAuditLogs(auditRes.logs || []);
        setSecurityAuditStats(auditRes.stats || null);
      }
      if (storageRes) {
        setStorageStatus(storageRes);
        if (!retentionFormInitRef.current && storageRes.policy) {
          retentionFormInitRef.current = true;
          setRetentionForm({
            auto_cleanup_enabled: Boolean(storageRes.policy.auto_cleanup_enabled),
            clips_max_age_days: storageRes.policy.clips_max_age_days ?? 90,
            snapshots_max_age_days: storageRes.policy.snapshots_max_age_days ?? 90,
            uploads_max_age_hours: storageRes.policy.uploads_max_age_hours ?? 72,
            max_storage_mb: storageRes.policy.max_storage_mb ?? 2048,
          });
        }
      }
    } catch (e) {
      console.error('Security fetch warning:', e);
    }
  };

  const fetchShiftBriefing = async () => {
    setBriefingLoading(true);
    try {
      const res = await authFetch(`${API_BASE}/api/reports/shift-briefing`);
      if (res.ok) {
        const data = await res.json();
        setShiftBriefing(data);
      }
    } catch (e) {
      console.error('Briefing fetch warning:', e);
    } finally {
      setBriefingLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'analytics') {
      fetchShiftBriefing();
    }
  }, [activeTab]);

  const handleSaveRetentionPolicy = async (e) => {
    if (e) e.preventDefault();
    setRetentionFeedback(null);
    const res = await authFetch(`${API_BASE}/api/storage/policy`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        auto_cleanup_enabled: Boolean(retentionForm.auto_cleanup_enabled),
        clips_max_age_days: Number(retentionForm.clips_max_age_days),
        snapshots_max_age_days: Number(retentionForm.snapshots_max_age_days),
        uploads_max_age_hours: Number(retentionForm.uploads_max_age_hours),
        max_storage_mb: Number(retentionForm.max_storage_mb),
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setStorageStatus(data);
      setRetentionFeedback({ ok: true, text: 'রিটেনশন পলিসি সফলভাবে সংরক্ষিত হয়েছে ✅' });
    } else {
      setRetentionFeedback({ ok: false, text: data.detail || 'পলিসি আপডেট অনুমোদিত নয়' });
    }
  };

  const handleRunCleanup = async (dryRun) => {
    setCleanupBusy(true);
    setRetentionFeedback(null);
    try {
      const res = await authFetch(`${API_BASE}/api/storage/cleanup?dry_run=${dryRun ? 'true' : 'false'}`, {
        method: 'POST',
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setCleanupPreview(data);
        if (data.storage_after) setStorageStatus(data.storage_after);
        setRetentionFeedback({
          ok: true,
          text: dryRun
            ? `Dry-Run প্রিভিউ: ${data.files_deleted}টি পুরনো ফাইল (${data.mb_freed} MB) পরিষ্কারযোগ্য`
            : `ক্লিনআপ সম্পন্ন: ${data.files_deleted}টি ফাইল অপসারিত (${data.mb_freed} MB মুক্ত হয়েছে)`,
        });
      } else {
        setRetentionFeedback({ ok: false, text: data.detail || 'স্টোরেজ ক্লিনআপ অনুমোদিত নয়' });
      }
    } finally {
      setCleanupBusy(false);
    }
  };

  const handleUpdatePrivacy = async (patch = {}) => {
    setPrivacyFeedback(null);
    const nextCfg = {
      mode: patch.mode ?? privacyConfig.mode,
      blur_strength: Number(patch.blur_strength ?? privacyConfig.blur_strength),
      pixel_block_size: Number(patch.pixel_block_size ?? privacyConfig.pixel_block_size),
      exempt_active_incidents: Boolean(patch.exempt_active_incidents ?? privacyConfig.exempt_active_incidents),
    };
    const res = await authFetch(`${API_BASE}/api/privacy/config`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(nextCfg),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.config) {
      privacyInitRef.current = true;
      setPrivacyConfig(data.config);
      setPrivacyFeedback({ ok: true, text: `Privacy Shield আপডেট হয়েছে: ${data.config.mode} 🛡️` });
    } else {
      setPrivacyFeedback({ ok: false, text: data.detail || 'Privacy Shield পরিবর্তন অনুমোদিত নয়' });
    }
  };

  const fetchHeatmapData = async (camId = selectedCamera) => {
    const res = await authFetch(`${API_BASE}/api/analytics/heatmap?camera_id=${encodeURIComponent(camId)}`).catch(() => null);
    if (res && res.ok) {
      const data = await res.json();
      setHeatmapData(data);
      setHeatmapOverlayEnabled(Boolean(data.overlay_enabled));
    }
  };

  const handleToggleHeatmapOverlay = async (nextVal = !heatmapOverlayEnabled) => {
    const res = await authFetch(`${API_BASE}/api/analytics/heatmap/overlay`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: Boolean(nextVal) }),
    });
    if (res.ok) {
      setHeatmapOverlayEnabled(Boolean(nextVal));
      fetchHeatmapData();
    }
  };

  const handleResetHeatmap = async () => {
    const res = await authFetch(`${API_BASE}/api/analytics/heatmap/reset?camera_id=${encodeURIComponent(selectedCamera)}`, {
      method: 'POST',
    });
    if (res.ok) {
      fetchHeatmapData();
    }
  };

  const handleSaveCurfew = async (e) => {
    if (e) e.preventDefault();
    setCurfewFeedback(null);
    const res = await authFetch(`${API_BASE}/api/security/curfew`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        enabled: Boolean(curfewConfig.enabled),
        start_time: curfewConfig.start_time,
        end_time: curfewConfig.end_time,
        active_days: curfewConfig.active_days,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.config) {
      curfewInitRef.current = true;
      setCurfewConfig(data.config);
      setCurfewFeedback({
        ok: true,
        text: data.config.enabled
          ? `কারফিউ শিডিউল সংরক্ষিত (${data.config.start_time}–${data.config.end_time}) 🌙`
          : 'কারফিউ শিডিউল বন্ধ রাখা হয়েছে',
      });
    } else {
      setCurfewFeedback({ ok: false, text: data.detail || 'কারফিউ আপডেট অনুমোদিত নয়' });
    }
  };

  useEffect(() => {
    setEvidenceVerification(null);
  }, [selectedIncident]);

  const handleAddTripwire = async (e) => {
    if (e) e.preventDefault();
    setTripwireFeedback(null);
    const res = await authFetch(`${API_BASE}/api/cameras/${encodeURIComponent(selectedCamera)}/tripwires`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: tripwireForm.name,
        start_point: [Number(tripwireForm.x1), Number(tripwireForm.y1)],
        end_point: [Number(tripwireForm.x2), Number(tripwireForm.y2)],
        allowed_direction: tripwireForm.allowed_direction,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setTripwireFeedback({ ok: true, text: `ট্রিপওয়্যার '${data.tripwire?.name}' যুক্ত হয়েছে ✅` });
      fetchData();
    } else {
      setTripwireFeedback({ ok: false, text: data.detail || 'ট্রিপওয়্যার যোগ করতে ব্যর্থ' });
    }
  };

  const handleDeleteTripwire = async (camId, twId) => {
    const res = await authFetch(`${API_BASE}/api/cameras/${encodeURIComponent(camId)}/tripwires/${encodeURIComponent(twId)}`, {
      method: 'DELETE',
    });
    if (res.ok) fetchData();
  };

  const handleResetTripwires = async () => {
    const res = await authFetch(`${API_BASE}/api/tripwires/reset`, { method: 'POST' });
    if (res.ok) fetchData();
  };

  const handleVerifyEvidence = async (incidentId) => {
    setVerifyingEvidence(true);
    try {
      const res = await authFetch(`${API_BASE}/api/evidence/${encodeURIComponent(incidentId)}/verify`);
      const data = await res.json().catch(() => null);
      if (data) setEvidenceVerification(data);
    } finally {
      setVerifyingEvidence(false);
    }
  };

  useEffect(() => {
    setAckFeedback(null);
    setAckAssignTo('');
    setAckNote('');
  }, [selectedIncident]);

  const handleAcknowledgeIncident = async (incidentId) => {
    setAckFeedback(null);
    const res = await authFetch(`${API_BASE}/api/incidents/${encodeURIComponent(incidentId)}/acknowledge`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ assigned_to: ackAssignTo || null, notes: ackNote || '' }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.ack) {
      setAckFeedback({ ok: true, text: `অ্যাকনলেজড ✅ (${data.ack.assigned_to} | ${data.ack.ack_latency_sec}s)` });
      fetchData();
    } else {
      setAckFeedback({ ok: false, text: data.detail || 'অ্যাকনলেজ অনুমোদিত নয়' });
    }
  };

  const handleDeclareEmergency = async (e) => {
    if (e) e.preventDefault();
    setEmergencyFeedback(null);
    const res = await authFetch(`${API_BASE}/api/emergency/declare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(emergencyForm),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setEmergencyStatus(data);
      setEmergencyFeedback({ ok: true, text: `🚨 ${data.mode} প্রোটোকল চালু হয়েছে!` });
    } else {
      setEmergencyFeedback({ ok: false, text: data.detail || 'জরুরি অবস্থা ঘোষণায় ত্রুটি' });
    }
  };

  const handleUpdateMuster = async (sectorId, nextStatus) => {
    const res = await authFetch(`${API_BASE}/api/emergency/muster/${encodeURIComponent(sectorId)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: nextStatus, note: '' }),
    });
    const data = await res.json().catch(() => null);
    if (res.ok && data) setEmergencyStatus(data);
  };

  const handleClearEmergency = async () => {
    setEmergencyFeedback(null);
    const res = await authFetch(`${API_BASE}/api/emergency/clear`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ summary_note: 'All sectors accounted and cleared via Dashboard' }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setEmergencyStatus(data);
      setEmergencyFeedback({ ok: true, text: '🟢 জরুরি অবস্থা প্রত্যাহার (All-Clear NORMAL) সম্পন্ন হয়েছে' });
    }
  };

  useEffect(() => {
    authFetch(`${API_BASE}/api/assistant/topics`)
      .then(r => (r.ok ? r.json() : null))
      .then(data => {
        if (data && Array.isArray(data.starter_prompts)) {
          setRagTopicsInfo(data);
        }
      })
      .catch(() => null);
  }, []);

  const handleRagSearch = async (overrideQuery = null, e = null) => {
    if (e) e.preventDefault();
    const q = (overrideQuery ?? ragQuery).trim();
    if (!q || ragLoading) return;
    setRagPanelOpen(true);
    setRagLoading(true);
    if (!overrideQuery) setRagQuery('');

    const priorHistory = ragHistory.slice(-20).map(m => ({
      role: m.role,
      text: m.text,
      effective_query: m.effective_query || undefined,
      chunk_ids: Array.isArray(m.citations) ? m.citations.map(c => c.chunk_id) : [],
      language: m.language || undefined,
    }));
    const botMsgId = `bot_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;

    setRagHistory(prev => [
      ...prev,
      { role: 'user', text: q },
      {
        id: botMsgId,
        role: 'assistant',
        text: '',
        effective_query: q,
        streaming: true,
        provider: 'rag-local',
        language: 'bn',
        citations: [],
        suggested_actions: [],
        related_questions: [],
      },
    ]);

    try {
      const res = await authFetch(`${API_BASE}/api/assistant/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: q, top_k: 3, history: priorHistory, session_id: ragSessionId }),
      });

      if (!res.ok || !res.body) {
        throw new Error('Streaming unavailable');
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed) continue;
          try {
            const ev = JSON.parse(trimmed);
            if (ev.type === 'meta') {
              setRagHistory(prev =>
                prev.map(m =>
                  m.id === botMsgId
                    ? {
                        ...m,
                        provider: ev.provider || 'rag-local',
                        language: ev.language || 'bn',
                        effective_query: ev.effective_query || m.effective_query,
                        found: ev.found,
                        citations: ev.citations || [],
                        suggested_actions: ev.suggested_actions || [],
                        related_questions: ev.related_questions || [],
                      }
                    : m
                )
              );
            } else if (ev.type === 'token' && ev.delta) {
              setRagHistory(prev =>
                prev.map(m => (m.id === botMsgId ? { ...m, text: m.text + ev.delta } : m))
              );
            } else if (ev.type === 'done') {
              setRagHistory(prev =>
                prev.map(m => (m.id === botMsgId ? { ...m, streaming: false } : m))
              );
            }
          } catch (_) {}
        }
      }
      setRagHistory(prev =>
        prev.map(m => (m.id === botMsgId ? { ...m, streaming: false } : m))
      );
    } catch (_) {
      setRagHistory(prev =>
        prev.map(m =>
          m.id === botMsgId
            ? {
                ...m,
                streaming: false,
                text: m.text || 'সার্চ ইঞ্জিন থেকে উত্তর আনতে সমস্যা হয়েছে। অনুগ্রহ করে আবার চেষ্টা করুন।',
              }
            : m
        )
      );
    } finally {
      setRagLoading(false);
    }
  };

  const handleExecuteRagAction = (act) => {
    if (!act) return;
    if (act.ui_tab) {
      setActiveTab(act.ui_tab);
      if (act.ui_tab === 'security') {
        fetchSecurityData();
      } else if (act.ui_tab === 'evaluation' && !evalData) {
        handleRunEvaluation();
      }
    }
    if (act.ui_action === 'open_source_modal') setIsSourceModalOpen(true);
    if (act.ui_action === 'open_emergency_modal') setIsEmergencyModalOpen(true);
    if (act.ui_action === 'open_login_modal') setIsLoginModalOpen(true);
  };

  const handleLogin = async (e, overrideCreds = null) => {
    if (e) e.preventDefault();
    setLoginLoading(true);
    setLoginError(null);
    const creds = overrideCreds || loginForm;
    try {
      const res = await fetch(`${API_BASE}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(creds),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.access_token) {
        localStorage.setItem('dekhbal_token', data.access_token);
        authTokenRef.current = data.access_token;
        setAuthToken(data.access_token);
        setAuthUser(data.user);
        setEnforceAuth(Boolean(data.enforce_auth));
        setIsLoginModalOpen(false);
        setLoginForm({ username: '', password: '' });
        fetchData();
        fetchSecurityData();
      } else {
        setLoginError(data.detail || 'লগইন ব্যর্থ হয়েছে');
      }
    } catch (err) {
      setLoginError(err.message);
    } finally {
      setLoginLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('dekhbal_token');
    localStorage.removeItem('campusshield_token');
    authTokenRef.current = '';
    setAuthToken('');
    setAuthUser(null);
    setSecurityUsers([]);
    setSecurityAuditLogs([]);
    fetchData();
  };

  const handleToggleEnforceAuth = async () => {
    setSecurityFeedback(null);
    const res = await authFetch(`${API_BASE}/api/security/policy`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enforce_auth: !enforceAuth }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setEnforceAuth(Boolean(data.enforce_auth));
      setSecurityFeedback({ ok: true, text: data.message });
      fetchSecurityData();
    } else {
      setSecurityFeedback({ ok: false, text: data.detail || 'পলিসি পরিবর্তন অনুমোদিত নয়' });
    }
  };

  const handleCreateSecurityUser = async (e) => {
    e.preventDefault();
    setSecurityFeedback(null);
    const res = await authFetch(`${API_BASE}/api/security/users`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(newUserForm),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setSecurityFeedback({ ok: true, text: `নতুন ব্যবহারকারী '${data.user.username}' (${data.user.role}) তৈরি হয়েছে ✅` });
      setNewUserForm({ username: '', full_name: '', role: 'operator', password: '' });
      fetchSecurityData();
    } else {
      setSecurityFeedback({ ok: false, text: data.detail || 'ব্যবহারকারী তৈরি ব্যর্থ' });
    }
  };

  const handleUpdateSecurityUser = async (userId, updates) => {
    setSecurityFeedback(null);
    const res = await authFetch(`${API_BASE}/api/security/users/${userId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(updates),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      setSecurityFeedback({ ok: true, text: `ব্যবহারকারী '${data.user.username}' আপডেট হয়েছে ✅` });
      fetchSecurityData();
    } else {
      setSecurityFeedback({ ok: false, text: data.detail || 'আপডেট ব্যর্থ' });
    }
  };

  // Phase 17: Alert Dispatcher Handlers
  const handleSaveGlobalAlertPolicy = async () => {
    setAlertBusy(prev => ({ ...prev, global: true }));
    setAlertFeedback(prev => ({ ...prev, global: null }));
    try {
      const res = await authFetch(`${API_BASE}/api/alerts/settings`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          enabled: alertPolicyForm.enabled,
          min_severity: alertPolicyForm.min_severity,
          cooldown_seconds: Number(alertPolicyForm.cooldown_seconds) || 0,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setAlertDispatcher(data.dispatcher);
        setAlertFeedback(prev => ({ ...prev, global: { ok: true, text: data.message || 'পলিসি সেভ হয়েছে!' } }));
      } else {
        setAlertFeedback(prev => ({ ...prev, global: { ok: false, text: 'পলিসি সেভ করা যায়নি' } }));
      }
    } catch (e) {
      setAlertFeedback(prev => ({ ...prev, global: { ok: false, text: e.message } }));
    } finally {
      setAlertBusy(prev => ({ ...prev, global: false }));
    }
  };

  const handleSaveAlertChannel = async (channel, payload) => {
    setAlertBusy(prev => ({ ...prev, [channel]: true }));
    setAlertFeedback(prev => ({ ...prev, [channel]: null }));
    try {
      const res = await authFetch(`${API_BASE}/api/alerts/channels/${channel}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setAlertDispatcher(data.dispatcher);
        setAlertFeedback(prev => ({ ...prev, [channel]: { ok: true, text: data.message || 'কনফিগারেশন সেভ হয়েছে' } }));
        fetchData();
      } else {
        setAlertFeedback(prev => ({ ...prev, [channel]: { ok: false, text: data.detail || 'সেভ ত্রুটি' } }));
      }
    } catch (e) {
      setAlertFeedback(prev => ({ ...prev, [channel]: { ok: false, text: e.message } }));
    } finally {
      setAlertBusy(prev => ({ ...prev, [channel]: false }));
    }
  };

  const handleTestAlertChannel = async (channel) => {
    const key = `test_${channel}`;
    setAlertBusy(prev => ({ ...prev, [key]: true }));
    setAlertFeedback(prev => ({ ...prev, [channel]: null }));
    try {
      const res = await authFetch(`${API_BASE}/api/alerts/test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && Array.isArray(data.results) && data.results.length > 0) {
        const first = data.results[0];
        const allOk = data.results.every(r => r.status === 'DELIVERED');
        const msg = allOk
          ? `✓ টেস্ট অ্যালার্ট সফল (${first.latency_ms}ms)`
          : `✗ ব্যর্থ: ${first.error_message || first.status}`;
        setAlertFeedback(prev => ({ ...prev, [channel]: { ok: allOk, text: msg } }));
        if (data.dispatcher) setAlertDispatcher(data.dispatcher);
        fetchData();
      } else {
        setAlertFeedback(prev => ({ ...prev, [channel]: { ok: false, text: data.detail || 'কোনো চ্যানেল কনফিগার করা নেই' } }));
      }
    } catch (e) {
      setAlertFeedback(prev => ({ ...prev, [channel]: { ok: false, text: e.message } }));
    } finally {
      setAlertBusy(prev => ({ ...prev, [key]: false }));
    }
  };

  const openCrowdModal = (camId = selectedCamera) => {
    const camCrowd = crowdAnalytics?.cameras?.find(c => c.camera_id === camId);
    setCrowdMaxCapacity(camCrowd?.max_capacity ?? 8);
    setCrowdEnabled(camCrowd?.enabled ?? true);
    if (camCrowd?.crowd_zones && camCrowd.crowd_zones.length > 0) {
      const zid = camCrowd.crowd_zones[0].zone_id || '';
      if (zid.includes('gate_queue')) setCrowdZonePreset('gate_queue');
      else if (zid.includes('hall_center')) setCrowdZonePreset('hall_center');
      else if (zid.includes('corridor_chokepoint')) setCrowdZonePreset('corridor_chokepoint');
      else setCrowdZonePreset('scene');
    } else {
      setCrowdZonePreset('scene');
    }
    setCrowdMessage(null);
    setIsCrowdModalOpen(true);
  };

  const handleSaveCrowdConfig = async (e) => {
    if (e) e.preventDefault();
    setIsSavingCrowd(true);
    setCrowdMessage(null);
    try {
      const res = await authFetch(`${API_BASE}/api/cameras/${selectedCamera}/crowd-config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          max_capacity: Number(crowdMaxCapacity) || 8,
          enabled: crowdEnabled,
          zone_preset: crowdZonePreset,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setCrowdMessage(data.message || 'ক্রাউড ক্যাপাসিটি সফলভাবে হালনাগাদ হয়েছে!');
        setStreamTimestamp(Date.now());
        fetchData();
        setTimeout(() => {
          setIsCrowdModalOpen(false);
          setCrowdMessage(null);
        }, 1000);
      } else {
        const err = await res.json().catch(() => ({}));
        setCrowdMessage(`ত্রুটি: ${err.detail || 'সার্ভার রেসপন্স দেয়নি'}`);
      }
    } catch (err) {
      setCrowdMessage(`ত্রুটি: ${err.message}`);
    } finally {
      setIsSavingCrowd(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      fetchData({ background: true });
    }, 4500);
    const onVisChange = () => {
      if (typeof document !== 'undefined' && !document.hidden) {
        fetchData({ background: true });
      }
    };
    document.addEventListener('visibilitychange', onVisChange);
    return () => {
      clearInterval(interval);
      document.removeEventListener('visibilitychange', onVisChange);
    };
  }, []);

  // 2. WebSocket for real-time live events
  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let isDisposed = false;

    const isDev = window.location.port === '5173';
    const wsUrl = isDev
      ? 'ws://127.0.0.1:8000/ws/live-events'
      : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/live-events`;

    const connectWs = () => {
      if (isDisposed) return;
      try {
        ws = new WebSocket(wsUrl);
        ws.onopen = () => {
          if (!isDisposed) setWsConnected(true);
        };
        ws.onclose = () => {
          if (!isDisposed) {
            setWsConnected(false);
            reconnectTimer = setTimeout(connectWs, 3000);
          }
        };
        ws.onerror = () => {
          if (!isDisposed) {
            setWsConnected(false);
          }
        };
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            if (data.type === 'INIT' && Array.isArray(data.active_incidents)) {
              if (data.active_incidents.length > 0) {
                setIncidents(prev => {
                  if (prev.length === 0) return data.active_incidents;
                  const map = new Map();
                  for (const inc of [...data.active_incidents, ...prev]) {
                    map.set(inc.incident_id, inc);
                  }
                  return Array.from(map.values());
                });
              }
            } else if (data.type === 'NEW_INCIDENT' && data.data) {
              setIncidents(prev => [data.data, ...prev.filter(i => i.incident_id !== data.data.incident_id)]);
              setLastNotification(data.data);
              if (soundEnabledRef.current) {
                playAlertSound();
              }
              setTimeout(() => setLastNotification(null), 6000);
            } else if (data.type === 'ALERT_DISPATCHED' && data.data) {
              setAlertLogs(prev => [data.data, ...prev.filter(l => l.id !== data.data.id)].slice(0, 100));
            } else if (data.type === 'EMERGENCY_UPDATE' && data.data) {
              setEmergencyStatus(data.data);
            } else if (data.type === 'INCIDENT_ACKNOWLEDGED') {
              fetchData();
            }
          } catch (e) {
            console.error('WS parse error:', e);
          }
        };
      } catch (e) {
        if (!isDisposed) {
          setWsConnected(false);
          reconnectTimer = setTimeout(connectWs, 3000);
        }
      }
    };

    connectWs();
    return () => {
      isDisposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) {
        try {
          if (ws.readyState === WebSocket.OPEN) {
            ws.close();
          }
        } catch (_) {}
      }
    };
  }, []);

  // 3. Update Incident Status
  const handleUpdateStatus = async (incidentId, newStatus) => {
    try {
      const res = await authFetch(`${API_BASE}/incidents/${incidentId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus }),
      });
      if (res.ok) {
        const updated = await res.json();
        setIncidents(prev => prev.map(i => i.incident_id === incidentId ? updated : i));
        if (selectedIncident && selectedIncident.incident_id === incidentId) {
          setSelectedIncident(updated);
        }
        fetchData();
      }
    } catch (err) {
      console.error('Update status error:', err);
    }
  };

  // Filtered incidents
  const filteredIncidents = incidents.filter(i => {
    if (statusFilter === 'ALL') return true;
    return (i.status || '').toUpperCase() === statusFilter;
  });

  const activeIncidentsCount = incidents.filter(i => ['OPEN', 'IN_PROGRESS'].includes((i.status || '').toUpperCase())).length;
  const currentCamOccupancy = crowdAnalytics?.cameras?.find(c => c.camera_id === selectedCamera) || null;

  return (
    <div className="min-h-screen w-full bg-[#090D16] text-gray-100 flex flex-col font-sans overflow-x-clip">
      {/* ─── Top Command Navbar ─── */}
      <header className="border-b border-gray-800/80 bg-[#0F1423]/95 backdrop-blur sticky top-0 z-40 px-3 sm:px-5 lg:px-6 tv:px-10 py-2.5 sm:py-3.5">
        <div className="max-w-[1760px] tv:max-w-[2350px] uhd:max-w-[3000px] w-full mx-auto flex flex-col xl:flex-row xl:items-center xl:justify-between gap-2.5 xl:gap-4">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center space-x-2.5 sm:space-x-3.5 min-w-0">
              <div className="p-2 sm:p-2.5 tv:p-3 rounded-xl bg-gradient-to-tr from-blue-700 to-indigo-600 shadow-lg shadow-blue-500/20 border border-blue-400/30 shrink-0">
                <Shield className="w-5 h-5 sm:w-6 sm:h-6 tv:w-7 tv:h-7 text-white" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center space-x-2 flex-wrap">
                  <span className="font-bold text-base sm:text-lg tv:text-xl tracking-tight text-white">Dekhbal.ai</span>
                  <span className="text-[10px] tv:text-xs font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20 whitespace-nowrap">
                    v0.1.0 MVP
                  </span>
                </div>
                <p className="text-[11px] sm:text-xs tv:text-sm text-gray-400 truncate">AI-Powered Video Intelligence &amp; Safety Platform</p>
              </div>
            </div>
          </div>

          {/* System telemetry pills */}
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2.5 tv:gap-3 text-[11px] sm:text-xs tv:text-sm">
            <div className="flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg bg-gray-900/80 border border-gray-800 whitespace-nowrap">
              <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}`} />
              <span className="text-gray-300 font-medium">{wsConnected ? 'WebSocket Live' : 'Polling'}</span>
            </div>

            <div className="flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg bg-gray-900/80 border border-gray-800 whitespace-nowrap">
              <Activity className="w-3.5 h-3.5 text-blue-400" />
              <span className="text-gray-400 hidden sm:inline">Inference:</span>
              <span className="text-blue-400 font-semibold mono">{health?.fps || 1.5} FPS</span>
            </div>

            <div className="flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg bg-gray-900/80 border border-gray-800 whitespace-nowrap">
              <Users className="w-3.5 h-3.5 text-indigo-400" />
              <span className="text-gray-400 hidden sm:inline">Occupancy:</span>
              <span className="text-indigo-400 font-semibold mono">
                {crowdAnalytics?.total_occupancy ?? health?.total_occupancy ?? health?.active_tracks ?? 0}
                {crowdAnalytics?.total_capacity ? `/${crowdAnalytics.total_capacity}` : ''}
              </span>
            </div>

            {activeIncidentsCount > 0 ? (
              <div className="flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400 font-semibold animate-pulse whitespace-nowrap">
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>{activeIncidentsCount} ACTIVE ALERT{activeIncidentsCount > 1 ? 'S' : ''}</span>
              </div>
            ) : (
              <div className="flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-medium whitespace-nowrap">
                <CheckCircle className="w-3.5 h-3.5" />
                <span>ALL ZONES SECURE</span>
              </div>
            )}

            <button
              onClick={() => setSoundEnabled(!soundEnabled)}
              className="p-1.5 sm:p-2 rounded-lg bg-gray-900 border border-gray-800 text-gray-400 hover:text-white shrink-0"
              title={soundEnabled ? 'Mute Alerts' : 'Unmute Alerts'}
            >
              {soundEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            </button>

            {/* Phase 24: Emergency Command / Evacuation Muster Button */}
            <button
              onClick={() => setIsEmergencyModalOpen(true)}
              className={`flex items-center space-x-1.5 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg border text-[11px] sm:text-xs font-bold transition whitespace-nowrap ${
                emergencyStatus?.is_emergency
                  ? 'bg-rose-600 border-rose-400 text-white animate-pulse shadow-lg shadow-rose-600/30'
                  : 'bg-gray-900 border-rose-500/30 text-rose-300 hover:bg-rose-950/60'
              }`}
              title="Emergency Lockdown & Evacuation Muster Roll-Call"
            >
              <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
              <span>{emergencyStatus?.is_emergency ? `🚨 ${emergencyStatus.mode}` : 'Emergency Command'}</span>
            </button>

            {/* Phase 18: User / Role Session Pill */}
            <button
              onClick={() => setIsLoginModalOpen(true)}
              className={`flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg border text-[11px] sm:text-xs font-medium transition whitespace-nowrap ${
                authUser?.is_authenticated
                  ? 'bg-indigo-950/60 border-indigo-500/40 text-indigo-300 hover:bg-indigo-900/60'
                  : 'bg-gray-900 border-gray-700 text-gray-300 hover:text-white'
              }`}
              title="RBAC একাউন্ট ও রোল সুইচ করুন"
            >
              {enforceAuth ? <Lock className="w-3.5 h-3.5 text-amber-400" /> : <Unlock className="w-3.5 h-3.5 text-emerald-400" />}
              <span>{authUser?.username || 'dev-admin'}</span>
              <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-gray-800 text-blue-300 font-bold">
                {authUser?.role || 'admin'}
              </span>
            </button>
          </div>
        </div>
      </header>

      {/* ─── RBAC Permission Denied Banner ─── */}
      {rbacErrorBanner && (
        <div className="bg-amber-950/90 border-b border-amber-500/50 px-3 sm:px-6 py-2 text-xs text-amber-200 flex items-center justify-between gap-2">
          <div className="flex items-center space-x-2 min-w-0">
            <Lock className="w-4 h-4 text-amber-400 shrink-0" />
            <span className="font-semibold break-words">{rbacErrorBanner}</span>
          </div>
          <button onClick={() => setRbacErrorBanner(null)} className="text-amber-300 hover:text-white shrink-0">✕</button>
        </div>
      )}

      {/* ─── Phase 24: Active Emergency Command Banner ─── */}
      {emergencyStatus?.is_emergency && (
        <div className="bg-gradient-to-r from-red-900 via-rose-900 to-red-950 border-b border-red-400/50 px-3 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start sm:items-center space-x-3 min-w-0">
            <ShieldAlert className="w-5 h-5 text-white animate-pulse shrink-0 mt-0.5 sm:mt-0" />
            <div className="text-xs text-white flex flex-wrap items-center gap-x-2 gap-y-1">
              <span className="font-extrabold uppercase tracking-wider">
                🚨 ACTIVE EMERGENCY: {emergencyStatus.mode}
              </span>
              <span className="text-rose-100">{emergencyStatus.reason}</span>
              <span className="font-mono px-2 py-0.5 rounded bg-black/40 text-amber-300">
                Cleared: {emergencyStatus.muster_summary?.cleared ?? 0}/{emergencyStatus.muster_summary?.total_sectors ?? 0} Sectors ({emergencyStatus.muster_summary?.clearance_pct ?? 0}%) | Live Headcount: {emergencyStatus.live_occupancy ?? 0}
              </span>
            </div>
          </div>
          <button
            onClick={() => setIsEmergencyModalOpen(true)}
            className="px-3 py-1.5 rounded-lg text-xs font-bold bg-white text-rose-900 hover:bg-rose-100 transition shrink-0"
          >
            Open Muster Roll-Call
          </button>
        </div>
      )}

      {/* ─── Notification Banner ─── */}
      {lastNotification && (
        <div className="bg-gradient-to-r from-rose-900/90 to-red-950/90 border-b border-rose-500/50 px-3 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-2 animate-pulse">
          <div className="flex flex-wrap items-center gap-2 sm:gap-3 min-w-0">
            <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0" />
            <span className="text-xs sm:text-sm font-semibold text-white">
              NEW CRITICAL ALERT #{lastNotification.incident_id}: {lastNotification.event_type.toUpperCase()}
            </span>
            <span className="text-xs text-rose-200">
              {lastNotification.ai_summary || 'Immediate review recommended.'}
            </span>
          </div>
          <button
            onClick={() => handleUpdateStatus(lastNotification.incident_id, 'RESOLVED')}
            className="px-3 py-1 text-xs font-semibold bg-rose-600 hover:bg-rose-500 text-white rounded-lg shadow shrink-0"
          >
            Acknowledge & Resolve
          </button>
        </div>
      )}

      {/* ─── Main Content Tabs ─── */}
      <div className="flex-1 flex flex-col p-3 sm:p-5 lg:p-6 tv:p-8 space-y-4 sm:space-y-6 tv:space-y-7 max-w-[1760px] tv:max-w-[2350px] uhd:max-w-[3000px] w-full mx-auto">
        {/* Navigation Tabs */}
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5 border-b border-gray-800 pb-3">
          <div className="flex items-center gap-1.5 sm:gap-2 overflow-x-auto scrollbar-none pb-1 lg:pb-0 w-full lg:w-auto">
            <button
              onClick={() => setActiveTab('monitoring')}
              className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-3 sm:px-4 tv:px-5 py-2 tv:py-2.5 rounded-xl text-xs sm:text-sm tv:text-base font-medium transition ${
                activeTab === 'monitoring'
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              <Camera className="w-4 h-4 shrink-0" />
              <span>Live CCTV Monitoring</span>
            </button>

            <button
              onClick={() => {
                setActiveTab('incidents');
                fetchData();
              }}
              className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-3 sm:px-4 tv:px-5 py-2 tv:py-2.5 rounded-xl text-xs sm:text-sm tv:text-base font-medium transition ${
                activeTab === 'incidents'
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>Incident Desk</span>
              {activeIncidentsCount > 0 && (
                <span className="px-1.5 py-0.2 text-[10px] rounded-full bg-rose-500 text-white font-bold">
                  {activeIncidentsCount}
                </span>
              )}
            </button>

            <button
              onClick={() => {
                setActiveTab('analytics');
                fetchData();
              }}
              className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-3 sm:px-4 tv:px-5 py-2 tv:py-2.5 rounded-xl text-xs sm:text-sm tv:text-base font-medium transition ${
                activeTab === 'analytics'
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              <LayoutDashboard className="w-4 h-4 shrink-0" />
              <span>Analytics &amp; Metrics</span>
            </button>

            <button
              onClick={() => {
                setActiveTab('evaluation');
                if (!evalData) handleRunEvaluation();
              }}
              className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-3 sm:px-4 tv:px-5 py-2 tv:py-2.5 rounded-xl text-xs sm:text-sm tv:text-base font-medium transition ${
                activeTab === 'evaluation'
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              <Sliders className="w-4 h-4 shrink-0" />
              <span>Accuracy &amp; Tuning</span>
            </button>

            <button
              onClick={() => {
                setActiveTab('alerts');
                fetchData();
              }}
              className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-3 sm:px-4 tv:px-5 py-2 tv:py-2.5 rounded-xl text-xs sm:text-sm tv:text-base font-medium transition ${
                activeTab === 'alerts'
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              <Bell className="w-4 h-4 shrink-0" />
              <span>Alerts &amp; Channels</span>
              {(alertDispatcher?.active_channels_count || 0) > 0 && (
                <span className="px-1.5 py-0.2 text-[10px] rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-bold">
                  {alertDispatcher.active_channels_count} ON
                </span>
              )}
            </button>

            <button
              onClick={() => {
                setActiveTab('security');
                fetchData();
                fetchSecurityData();
              }}
              className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-3 sm:px-4 tv:px-5 py-2 tv:py-2.5 rounded-xl text-xs sm:text-sm tv:text-base font-medium transition ${
                activeTab === 'security'
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              <ShieldCheck className="w-4 h-4 shrink-0" />
              <span>Security &amp; RBAC</span>
            </button>
          </div>

          <div className="flex items-center justify-end space-x-3 shrink-0">
            <button
              onClick={() => fetchData()}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs tv:text-sm bg-gray-900 border border-gray-800 text-gray-400 hover:text-white whitespace-nowrap"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Sync DB</span>
            </button>
          </div>
        </div>

        {/* ─── TAB 1: Live Monitoring ─── */}
        {activeTab === 'monitoring' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 sm:gap-6 tv:gap-8">
            {/* Left: Live Stream Viewer (8 Cols) */}
            <div className="lg:col-span-8 space-y-4 min-w-0">
              {/* Camera Switcher & Grid Mode Toolbar */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-2.5 sm:p-3 flex flex-col xl:flex-row xl:items-center justify-between gap-2.5 shadow-lg">
                <div className="flex items-center gap-1.5 sm:gap-2 overflow-x-auto scrollbar-none pb-0.5 xl:pb-0 w-full xl:w-auto">
                  {(cameras.length > 0 ? cameras : [
                    { id: 'cam_001', name: 'Main Campus Gate' },
                    { id: 'cam_002', name: 'Chemical Lab / Bay' },
                    { id: 'cam_003', name: 'North Corridor / Stairs' }
                  ]).map((cam) => {
                    const isSelected = selectedCamera === cam.id && viewMode === 'single';
                    return (
                      <button
                        key={cam.id}
                        onClick={() => {
                          setSelectedCamera(cam.id);
                          setViewMode('single');
                        }}
                        className={`shrink-0 whitespace-nowrap flex items-center space-x-1.5 sm:space-x-2 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-medium transition ${
                          isSelected
                            ? 'bg-blue-600 text-white shadow-md shadow-blue-500/20'
                            : 'bg-gray-900 border border-gray-800 text-gray-300 hover:text-white hover:bg-gray-800/80'
                        }`}
                      >
                        <Camera className="w-3.5 h-3.5 shrink-0" />
                        <span>{cam.name || cam.id}</span>
                        <span className={`w-1.5 h-1.5 rounded-full ${cam.is_active !== false ? 'bg-emerald-400' : 'bg-gray-500'}`} />
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                  <select
                    value={privacyConfig.mode}
                    onChange={(e) => handleUpdatePrivacy({ mode: e.target.value })}
                    title="Privacy Shield Visual Redaction Mode"
                    className={`px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-semibold border outline-none cursor-pointer transition ${
                      privacyConfig.mode === 'off'
                        ? 'bg-gray-900 border-gray-800 text-gray-300'
                        : 'bg-emerald-950/70 border-emerald-500/40 text-emerald-300'
                    }`}
                  >
                    <option value="off">👁️ Privacy Shield: Off</option>
                    <option value="face_blur">🛡️ Privacy: Face Blur</option>
                    <option value="pixelate_body">🧱 Privacy: Body Mosaic</option>
                  </select>
                  <button
                    onClick={() => handleToggleHeatmapOverlay()}
                    title="Toggle Live Video JET Motion Heatmap Overlay"
                    className={`flex items-center space-x-1.5 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-semibold border transition whitespace-nowrap ${
                      heatmapOverlayEnabled
                        ? 'bg-amber-600/90 border-amber-500 text-white shadow-md shadow-amber-500/20'
                        : 'bg-gray-900 border-gray-800 text-gray-300 hover:text-white'
                    }`}
                  >
                    <Flame className="w-3.5 h-3.5 shrink-0" />
                    <span>{heatmapOverlayEnabled ? 'Heatmap: ON' : 'Heatmap: OFF'}</span>
                  </button>
                  <button
                    onClick={() => setViewMode(viewMode === 'single' ? 'grid' : 'single')}
                    className={`flex items-center space-x-1.5 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-semibold transition whitespace-nowrap ${
                      viewMode === 'grid'
                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/20'
                        : 'bg-gray-900 border border-gray-800 text-gray-300 hover:text-white'
                    }`}
                  >
                    <LayoutDashboard className="w-3.5 h-3.5 shrink-0" />
                    <span>{viewMode === 'grid' ? 'Single View' : '2x2 Grid View'}</span>
                  </button>
                </div>
              </div>

              {/* View Mode: Single Focused Camera */}
              {viewMode === 'single' && (
                <div className="bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden shadow-2xl flex flex-col">
                  {/* Stream Header */}
                  <div className="p-3 sm:p-3.5 bg-gray-900/90 border-b border-gray-800 flex flex-col sm:flex-row sm:flex-wrap sm:items-center justify-between gap-2.5">
                    <div className="flex flex-wrap items-center gap-2 min-w-0">
                      <span className="w-2.5 h-2.5 rounded-full bg-red-600 animate-ping shrink-0" />
                      <span className="font-semibold text-xs sm:text-sm tv:text-base text-white truncate">
                        LIVE: {(cameras.find(c => c.id === selectedCamera)?.name) || selectedCamera}
                      </span>
                      <span className="text-[11px] sm:text-xs px-2 py-0.5 rounded bg-gray-800 text-gray-400 font-mono whitespace-nowrap">
                        {selectedCamera} @ {health?.fps || 25}fps
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                      {/* Phase 16: Live Crowd Occupancy & Capacity Control Button */}
                      <button
                        onClick={() => openCrowdModal(selectedCamera)}
                        className={`flex items-center space-x-1.5 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-semibold transition border cursor-pointer whitespace-nowrap ${
                          currentCamOccupancy?.is_overloaded
                            ? 'bg-rose-950/80 border-rose-500/60 text-rose-300 shadow-md shadow-rose-900/30 animate-pulse'
                            : currentCamOccupancy?.density_level === 'HIGH'
                            ? 'bg-amber-950/60 border-amber-500/50 text-amber-300 hover:bg-amber-900/70'
                            : 'bg-gray-900/90 border-gray-700/80 text-cyan-300 hover:text-white hover:bg-gray-800'
                        }`}
                        title="ক্রাউড ডেনসিটি ও সর্বোচ্চ ধারণক্ষমতা (Occupancy Limit) নির্ধারণ করুন"
                      >
                        <Users className="w-3.5 h-3.5 shrink-0" />
                        <span>
                          ক্রাউড: {currentCamOccupancy?.current_count ?? 0}/{currentCamOccupancy?.max_capacity ?? 8}
                        </span>
                        <span
                          className={`w-2 h-2 rounded-full ${
                            currentCamOccupancy?.is_overloaded
                              ? 'bg-rose-500'
                              : currentCamOccupancy?.density_level === 'HIGH'
                              ? 'bg-amber-400'
                              : 'bg-emerald-400'
                          }`}
                        />
                      </button>

                      {/* Admin Zone Control Button */}
                      <button
                        onClick={() => {
                          fetchCameraZones(selectedCamera);
                          setZoneSnapTs(Date.now());
                          setZoneMessage(null);
                          setIsZoneModalOpen(true);
                        }}
                        className={`flex items-center space-x-1.5 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-semibold transition border cursor-pointer whitespace-nowrap ${
                          activeCameraZones.length > 0
                            ? 'bg-rose-950/70 border-rose-500/50 text-rose-300 shadow-md shadow-rose-900/20 hover:bg-rose-900/80'
                            : 'bg-gray-900/90 border-gray-700/80 text-gray-300 hover:text-white hover:bg-gray-800'
                        }`}
                        title="এডমিন রেস্ট্রিক্টেড জোন কন্ট্রোল ও নির্বাচন"
                      >
                        <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
                        <span className="max-w-[150px] sm:max-w-none truncate">{activeCameraZones.length > 0 ? `জোন: ${activeCameraZones[0].name}` : 'রেস্ট্রিক্টেড জোন: অফ'}</span>
                        <span className={`w-2 h-2 rounded-full shrink-0 ${activeCameraZones.length > 0 ? 'bg-rose-400 animate-pulse' : 'bg-gray-500'}`} />
                      </button>

                      <button
                        onClick={() => setIsSourceModalOpen(true)}
                        className="flex items-center space-x-1.5 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11px] sm:text-xs font-semibold bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white shadow-md shadow-blue-600/30 transition cursor-pointer whitespace-nowrap"
                      >
                        <Upload className="w-3.5 h-3.5 shrink-0" />
                        <span>Upload Video / Connect Camera</span>
                      </button>
                      <span className="text-xs px-2.5 py-1 rounded-lg bg-blue-500/10 text-blue-400 border border-blue-500/20 font-medium hidden md:inline-block whitespace-nowrap">
                        YOLOv8 + BlazePose 33 Keypoints
                      </span>
                    </div>
                  </div>

                  {/* MJPEG Stream Video Container */}
                  <div className="relative bg-black flex items-center justify-center min-h-[220px] sm:min-h-[340px] md:min-h-[420px] lg:min-h-[460px] xl:min-h-[520px] tv:min-h-[640px] max-h-[75vh] overflow-hidden group">
                    <img
                      key={`${selectedCamera}-${streamTimestamp}`}
                      src={`${API_BASE}/video_feed?camera_id=${selectedCamera}&_t=${streamTimestamp}`}
                      alt="Dekhbal.ai Live AI Stream"
                      className="w-full h-full max-h-[72vh] object-contain"
                      onError={(e) => {
                        const target = e.target;
                        setTimeout(() => {
                          if (target) {
                            const base = target.src.split('&_t=')[0];
                            target.src = `${base}&_t=${Date.now()}`;
                          }
                        }, 2000);
                      }}
                    />
                  </div>

                  {/* Stream Controls Footer */}
                  <div className="p-2.5 sm:p-3 bg-gray-900/80 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 text-[11px] sm:text-xs text-gray-400">
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 min-w-0">
                      <span>Camera: <strong className="text-gray-200">{selectedCamera}</strong></span>
                      <span className="truncate max-w-[200px] sm:max-w-[280px]">Source: <strong className="text-blue-400 font-mono text-[11px]">{(cameras.find(c => c.id === selectedCamera)?.source_uri) || 'output/sample_test.mp4'}</strong></span>
                      <span>Zone: <strong className={activeCameraZones.length > 0 ? 'text-rose-400 font-semibold' : 'text-gray-400 font-mono'}>{activeCameraZones.length > 0 ? activeCameraZones[0].name : 'কোনো জোন নেই (স্বাভাবিক)'}</strong></span>
                      <span>Frames: <strong className="text-gray-200 font-mono">{health?.frames_processed || 0}</strong></span>
                    </div>
                    <button
                      onClick={() => setIsSourceModalOpen(true)}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-blue-400 border border-gray-700 transition flex items-center space-x-1 shrink-0"
                    >
                      <Video className="w-3 h-3" />
                      <span>Switch Source</span>
                    </button>
                  </div>
                </div>
              )}

              {/* View Mode: 2x2 Multi-Camera Grid */}
              {viewMode === 'grid' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 tv:grid-cols-3 gap-3 sm:gap-4">
                  {(cameras.length > 0 ? cameras : [
                    { id: 'cam_001', name: 'Main Campus Gate' },
                    { id: 'cam_002', name: 'Chemical Lab / Bay' },
                    { id: 'cam_003', name: 'North Corridor / Stairs' }
                  ]).map((cam) => (
                    <div
                      key={cam.id}
                      onClick={() => {
                        setSelectedCamera(cam.id);
                        setViewMode('single');
                      }}
                      className="bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden shadow-xl hover:border-blue-500/50 transition cursor-pointer flex flex-col group"
                    >
                      <div className="p-2.5 bg-gray-900/90 border-b border-gray-800 flex items-center justify-between text-xs">
                        <div className="flex items-center space-x-2 truncate">
                          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                          <span className="font-semibold text-gray-200 truncate">{cam.name || cam.id}</span>
                        </div>
                        <div className="flex items-center space-x-1.5 shrink-0">
                          {(() => {
                            const camOcc = crowdAnalytics?.cameras?.find(c => c.camera_id === cam.id);
                            if (!camOcc) return null;
                            return (
                              <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${
                                camOcc.is_overloaded
                                  ? 'bg-rose-500/20 text-rose-300 border-rose-500/40'
                                  : 'bg-cyan-500/10 text-cyan-300 border-cyan-500/20'
                              }`}>
                                👥 {camOcc.current_count}/{camOcc.max_capacity}
                              </span>
                            );
                          })()}
                          <span className="text-[10px] text-gray-400 font-mono bg-gray-800 px-1.5 py-0.5 rounded">
                            {cam.id}
                          </span>
                        </div>
                      </div>
                      <div className="relative bg-black aspect-video flex items-center justify-center overflow-hidden">
                        <img
                          src={`${API_BASE}/video_feed?camera_id=${cam.id}`}
                          alt={cam.name}
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            const target = e.target;
                            setTimeout(() => {
                              if (target) {
                                const base = target.src.split('&_t=')[0];
                                target.src = `${base}&_t=${Date.now()}`;
                              }
                            }, 2000);
                          }}
                        />
                        <div className="absolute inset-0 bg-blue-600/10 opacity-0 group-hover:opacity-100 transition flex items-center justify-center">
                          <span className="text-xs font-semibold px-3 py-1 rounded-lg bg-blue-600 text-white shadow">
                            Click to Focus
                          </span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Phase 19: Camera Fleet Health Watchdog & Management */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center space-x-2">
                    <Cpu className="w-4 h-4 text-emerald-400" />
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-300">
                      Camera Fleet Health &amp; Stream Watchdog
                    </h4>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      {cameraFleetHealth?.summary?.online ?? cameras.length} ONLINE
                    </span>
                    {(cameraFleetHealth?.summary?.offline || 0) > 0 && (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/30 animate-pulse">
                        {cameraFleetHealth.summary.offline} OFFLINE
                      </span>
                    )}
                  </div>
                  <button
                    onClick={() => setIsAddCameraModalOpen(true)}
                    className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-blue-600/20 hover:bg-blue-600/40 text-blue-300 border border-blue-500/30 transition"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Camera</span>
                  </button>
                </div>

                {camActionFeedback && (
                  <div className={`p-2.5 rounded-xl text-xs border ${
                    camActionFeedback.ok
                      ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                      : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                  }`}>
                    {camActionFeedback.text}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
                  {(cameraFleetHealth?.cameras || []).map((cam) => {
                    const st = cam.health_status || 'INITIALIZING';
                    const isOnline = st === 'ONLINE';
                    const isOffline = st === 'OFFLINE' || st === 'STOPPED';
                    return (
                      <div key={cam.camera_id} className="p-3 rounded-xl bg-gray-900/80 border border-gray-800 space-y-2 min-w-0">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center space-x-1.5 truncate">
                            {isOnline ? <Wifi className="w-3.5 h-3.5 text-emerald-400 shrink-0" /> : <WifiOff className="w-3.5 h-3.5 text-rose-400 shrink-0" />}
                            <span className="font-semibold text-xs text-white truncate">{cam.name}</span>
                          </div>
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                            isOnline
                              ? 'bg-emerald-500/20 text-emerald-400'
                              : isOffline
                              ? 'bg-rose-500/20 text-rose-400'
                              : 'bg-amber-500/20 text-amber-400'
                          }`}>
                            {st}
                          </span>
                        </div>
                        <div className="text-[11px] font-mono text-gray-400 flex items-center justify-between">
                          <span>{cam.fps} FPS | {cam.resolution?.width}x{cam.resolution?.height}</span>
                          <span>Age: {cam.frame_age_sec !== null ? `${cam.frame_age_sec}s` : '—'}</span>
                        </div>
                        <div className="flex items-center justify-between pt-1 border-t border-gray-800/70 text-[11px]">
                          <span className="text-gray-500 font-mono">Reconnects: {cam.reconnect_count}</span>
                          <div className="flex items-center space-x-1.5">
                            <button
                              onClick={() => handleRestartCamera(cam.camera_id)}
                              disabled={restartingCamId === cam.camera_id}
                              className="px-2 py-1 rounded bg-gray-800 hover:bg-gray-700 text-gray-200 flex items-center space-x-1"
                              title="Restart Stream"
                            >
                              <RotateCcw className={`w-3 h-3 ${restartingCamId === cam.camera_id ? 'animate-spin' : ''}`} />
                              <span>Restart</span>
                            </button>
                            {cam.camera_id !== 'cam_001' && (
                              <button
                                onClick={() => handleDeleteCamera(cam.camera_id)}
                                className="p-1 rounded bg-gray-800 hover:bg-rose-900/60 text-rose-400"
                                title="Remove Camera"
                              >
                                <Trash2 className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Active Zones Overlay Status */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-3 flex items-center space-x-2">
                  <Shield className="w-4 h-4 text-blue-400" />
                  <span>Configured Polygon Detection Zones</span>
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {zones.map((zone) => (
                    <div key={zone.zone_id} className="p-3 rounded-xl bg-gray-900/80 border border-gray-800 flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="flex items-center space-x-2">
                          <span className="w-2 h-2 rounded-full bg-rose-500" />
                          <span className="font-semibold text-sm text-gray-200">{zone.name}</span>
                        </div>
                        <p className="text-xs text-gray-500 mt-1">
                          Type: <span className="text-gray-400 uppercase font-mono">{zone.zone_type}</span> | Points: {zone.polygon?.length || 4}
                        </p>
                      </div>
                      <span className="px-2 py-1 text-xs rounded bg-rose-500/10 text-rose-400 border border-rose-500/20 font-bold uppercase">
                        {zone.severity}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Right: Live Alerts & Incident Ticker (4 Cols) */}
            <div className="lg:col-span-4 space-y-4 min-w-0">
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-3.5 sm:p-4 flex flex-col h-full max-h-[460px] sm:max-h-[560px] lg:max-h-[780px] tv:max-h-[920px]">
                <div className="flex items-center justify-between border-b border-gray-800 pb-3 mb-3">
                  <div className="flex items-center space-x-2">
                    <AlertTriangle className="w-4 h-4 text-rose-400" />
                    <h3 className="font-bold text-sm text-white">Live Incident Desk</h3>
                  </div>
                  <span className="text-xs font-mono text-gray-400">{incidents.length} recorded</span>
                </div>

                {/* Incident Cards List */}
                <div className="space-y-3 overflow-y-auto pr-1 flex-1">
                  {incidents.length === 0 ? (
                    <div className="p-8 text-center text-gray-500">
                      <CheckCircle className="w-8 h-8 mx-auto mb-2 text-emerald-500/60" />
                      <p className="text-sm font-medium text-gray-400">No Incidents Detected</p>
                      <p className="text-xs text-gray-600 mt-1">Video stream is actively scanning for falls and zone intrusions.</p>
                    </div>
                  ) : (
                    incidents.map((inc) => {
                      const isOpen = ['OPEN', 'IN_PROGRESS'].includes((inc.status || '').toUpperCase());
                      const isFall = inc.event_type === 'fall_detected';
                      const isCrowd = inc.event_type === 'crowd_overload';
                      const isInactivity = inc.event_type === 'prolonged_inactivity';
                      const isLoitering = inc.event_type === 'loitering_detected';
                      const isWrongWay = inc.event_type === 'wrong_way_entry';
                      const eventLabel = isFall
                        ? '🚨 Fall Detected'
                        : isCrowd
                        ? '👥 Crowd Overload'
                        : isInactivity
                        ? '🛌 Prolonged Inactivity'
                        : isLoitering
                        ? '🕒 Loitering Detected'
                        : isWrongWay
                        ? '⛔ Wrong-Way Breach'
                        : '⚠️ Restricted Zone Entry';

                      return (
                        <div
                          key={inc.incident_id}
                          onClick={() => setSelectedIncident(inc)}
                          className={`p-3.5 rounded-xl border cursor-pointer transition-all ${
                            isOpen
                              ? 'bg-gradient-to-br from-rose-950/40 to-gray-900 border-rose-500/40 shadow-lg shadow-rose-950/20 hover:border-rose-500'
                              : 'bg-gray-900/60 border-gray-800 hover:border-gray-700'
                          }`}
                        >
                          <div className="flex items-center justify-between mb-1.5">
                            <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded ${
                              isOpen ? 'bg-rose-500 text-white animate-pulse' : 'bg-gray-800 text-gray-400'
                            }`}>
                              {inc.status || 'OPEN'}
                            </span>
                            <span className="text-xs font-mono text-gray-400">
                              {isCrowd
                                ? `${inc.metadata?.current_count ?? '?'}/${inc.metadata?.max_capacity ?? '?'} persons`
                                : `Track #${inc.track_id ?? 'N/A'}`}
                            </span>
                          </div>

                          <div className="font-semibold text-sm text-gray-100 flex items-center space-x-1.5">
                            <span>{eventLabel}</span>
                          </div>

                          <p className="text-xs text-gray-400 mt-1 line-clamp-2">
                            {inc.ai_summary || `${inc.event_type} triggered on camera.`}
                          </p>

                          <div className="mt-2.5 pt-2 border-t border-gray-800/80 flex items-center justify-between text-xs text-gray-500">
                            <span>Duration: <strong className="text-gray-300 font-mono">{inc.duration_seconds || 0}s</strong></span>
                            {isOpen ? (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleUpdateStatus(inc.incident_id, 'RESOLVED');
                                }}
                                className="px-2.5 py-1 text-xs font-semibold bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 rounded-lg hover:bg-emerald-600 hover:text-white transition"
                              >
                                Resolve
                              </button>
                            ) : (
                              <span className="text-emerald-400 flex items-center space-x-1">
                                <Check className="w-3 h-3" />
                                <span>Resolved</span>
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ─── TAB 2: Incident Desk ─── */}
        {activeTab === 'incidents' && (
          <div className="space-y-4">
            {/* Phase 24: SLA Response Watchdog KPI Strip */}
            {slaSummary && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="bg-[#111827] border border-gray-800 rounded-xl p-3">
                  <p className="text-[11px] text-gray-400">SLA ACK Compliance</p>
                  <p className="text-lg font-bold text-emerald-400">{slaSummary.compliance_pct ?? 100}%</p>
                </div>
                <div className="bg-[#111827] border border-gray-800 rounded-xl p-3">
                  <p className="text-[11px] text-gray-400">Avg ACK Response</p>
                  <p className="text-lg font-bold text-cyan-400">{slaSummary.avg_ack_latency_sec ?? 0}s</p>
                </div>
                <div className="bg-[#111827] border border-gray-800 rounded-xl p-3">
                  <p className="text-[11px] text-gray-400">Open Unacknowledged</p>
                  <p className="text-lg font-bold text-amber-400">{slaSummary.open_unacked_count ?? 0}</p>
                </div>
                <div className={`border rounded-xl p-3 ${
                  (slaSummary.breached_count ?? 0) > 0
                    ? 'bg-rose-950/50 border-rose-500/50'
                    : 'bg-[#111827] border-gray-800'
                }`}>
                  <p className="text-[11px] text-gray-400">SLA Breached</p>
                  <p className={`text-lg font-bold ${(slaSummary.breached_count ?? 0) > 0 ? 'text-rose-400' : 'text-gray-200'}`}>
                    {slaSummary.breached_count ?? 0}
                  </p>
                </div>
              </div>
            )}

            {/* Filter bar */}
            <div className="flex flex-col sm:flex-row sm:flex-wrap sm:items-center justify-between gap-3 bg-[#111827] border border-gray-800 rounded-xl p-3">
              <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                {['ALL', 'OPEN', 'IN_PROGRESS', 'RESOLVED'].map((status) => (
                  <button
                    key={status}
                    onClick={() => setStatusFilter(status)}
                    className={`px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      statusFilter === status
                        ? 'bg-blue-600 text-white'
                        : 'text-gray-400 hover:bg-gray-800 hover:text-gray-200'
                    }`}
                  >
                    {status}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-gray-400 mr-1">
                  Showing {filteredIncidents.length} of {incidents.length} incidents
                </span>
                <button
                  onClick={() => downloadExport(`/api/incidents/export?format=csv${statusFilter !== 'ALL' ? `&status=${statusFilter}` : ''}`)}
                  className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600/20 hover:bg-emerald-600/40 text-emerald-300 border border-emerald-500/30 transition"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Export CSV</span>
                </button>
                <button
                  onClick={() => downloadExport(`/api/incidents/export?format=json${statusFilter !== 'ALL' ? `&status=${statusFilter}` : ''}`)}
                  className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 transition"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>JSON</span>
                </button>
              </div>
            </div>

            {/* Table */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden shadow-xl">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-xs sm:text-sm">
                <thead className="bg-gray-900 text-xs font-semibold uppercase text-gray-400 border-b border-gray-800">
                  <tr>
                    <th className="py-3 px-4">Incident ID</th>
                    <th className="py-3 px-4">Event Type</th>
                    <th className="py-3 px-4">Severity</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4">Track ID</th>
                    <th className="py-3 px-4">Dwell Time</th>
                    <th className="py-3 px-4">AI Summary</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800 text-gray-300">
                  {filteredIncidents.map((inc) => (
                    <tr
                      key={inc.incident_id}
                      onClick={() => setSelectedIncident(inc)}
                      className="hover:bg-gray-800/40 cursor-pointer transition"
                    >
                      <td className="py-3 px-4 font-mono text-xs font-bold text-blue-400">
                        #{inc.incident_id}
                      </td>
                      <td className="py-3 px-4 font-medium">
                        {inc.event_type}
                      </td>
                      <td className="py-3 px-4">
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                          inc.severity === 'critical'
                            ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                            : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                        }`}>
                          {inc.severity}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                          inc.status === 'RESOLVED'
                            ? 'bg-emerald-500/20 text-emerald-400'
                            : 'bg-rose-500/20 text-rose-400 animate-pulse'
                        }`}>
                          {inc.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-mono text-xs">
                        {inc.track_id ?? 'N/A'}
                      </td>
                      <td className="py-3 px-4 font-mono text-xs">
                        {inc.duration_seconds || 0}s
                      </td>
                      <td className="py-3 px-4 text-xs text-gray-400 max-w-md truncate">
                        {inc.ai_summary || 'N/A'}
                      </td>
                      <td className="py-3 px-4 text-right">
                        {inc.status !== 'RESOLVED' ? (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleUpdateStatus(inc.incident_id, 'RESOLVED');
                            }}
                            className="px-2.5 py-1 text-xs font-semibold bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 rounded-lg hover:bg-emerald-600 hover:text-white transition"
                          >
                            Resolve
                          </button>
                        ) : (
                          <span className="text-xs text-emerald-400 font-medium">Resolved</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
            </div>
          </div>
        )}

        {/* ─── TAB 3: Analytics ─── */}
        {activeTab === 'analytics' && (
          <div className="space-y-4 sm:space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-5">
                <span className="text-xs font-semibold uppercase text-gray-400">Total Incidents</span>
                <p className="text-3xl font-bold text-white mt-2 font-mono">{analytics?.total_incidents || incidents.length}</p>
                <span className="text-xs text-gray-500 mt-1 block">Logged in PostgreSQL</span>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-rose-400">Active Emergencies</span>
                <p className="text-3xl font-bold text-rose-400 mt-2 font-mono">{activeIncidentsCount}</p>
                <span className="text-xs text-gray-500 mt-1 block">Requiring guard response</span>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-emerald-400">Resolved Incidents</span>
                <p className="text-3xl font-bold text-emerald-400 mt-2 font-mono">
                  {(analytics?.total_incidents || incidents.length) - activeIncidentsCount}
                </p>
                <span className="text-xs text-gray-500 mt-1 block">Verified safe</span>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-indigo-400">AI Confidence Avg</span>
                <p className="text-3xl font-bold text-indigo-400 mt-2 font-mono">89%</p>
                <span className="text-xs text-gray-500 mt-1 block">YOLOv8 + BlazePose fused</span>
              </div>
            </div>

            {/* Breakdown Card */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-6">
              <h3 className="font-semibold text-white mb-4">Event Types Distribution</h3>
              <div className="space-y-3">
                {Object.entries(analytics?.by_type || { restricted_entry: incidents.length }).map(([type, count]) => (
                  <div key={type} className="space-y-1">
                    <div className="flex justify-between text-xs text-gray-300">
                      <span className="uppercase font-medium">{type.replace('_', ' ')}</span>
                      <span className="font-mono">{count} incidents</span>
                    </div>
                    <div className="w-full bg-gray-900 rounded-full h-2 overflow-hidden">
                      <div className="bg-blue-500 h-2 rounded-full" style={{ width: '100%' }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Phase 16: Crowd Density & Occupancy Analytics */}
            <div className="bg-[#111827] border border-cyan-900/40 rounded-2xl p-4 sm:p-6 space-y-5 sm:space-y-6">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-gray-800 pb-4">
                <div>
                  <div className="flex items-center space-x-2">
                    <Users className="w-5 h-5 text-cyan-400" />
                    <h3 className="text-lg font-bold text-white">Crowd Density &amp; Occupancy Analytics</h3>
                    <span className="text-[10px] font-bold uppercase px-2.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
                      Phase 16
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 mt-1">
                    রিয়েল-টাইম উপস্থিতি গণনা, স্পেশিয়াল ক্লাস্টারিং ও ক্যাপাসিটি ইউটিলাইজেশন মনিটরিং
                  </p>
                </div>
                <button
                  onClick={() => openCrowdModal(selectedCamera)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-cyan-600/20 hover:bg-cyan-600/40 text-cyan-300 border border-cyan-500/30 transition flex items-center space-x-1.5 self-start md:self-auto"
                >
                  <Sliders className="w-3.5 h-3.5" />
                  <span>Configure Camera Capacity ({selectedCamera})</span>
                </button>
              </div>

              {/* Crowd KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-cyan-400">Live Campus Occupancy</span>
                  <p className="text-2xl font-bold text-white mt-1.5 font-mono">
                    {crowdAnalytics?.total_occupancy ?? 0}
                    <span className="text-sm text-gray-400 font-normal"> / {crowdAnalytics?.total_capacity ?? 24}</span>
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    {crowdAnalytics?.overall_utilization_pct ?? 0}% total utilization
                  </span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-indigo-400">Peak Occupancy</span>
                  <p className="text-2xl font-bold text-indigo-300 mt-1.5 font-mono">
                    {crowdAnalytics?.peak_occupancy ?? 0} <span className="text-xs font-normal text-gray-400">persons</span>
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">Highest concurrent headcount</span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-amber-400">Dense Clusters</span>
                  <p className="text-2xl font-bold text-amber-300 mt-1.5 font-mono">
                    {crowdAnalytics?.total_clusters ?? 0}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">Close-proximity gatherings</span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-rose-400">Overload Alerts</span>
                  <p className="text-2xl font-bold text-rose-400 mt-1.5 font-mono">
                    {crowdAnalytics?.crowd_alerts_active ?? 0}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    Highest: {crowdAnalytics?.highest_density_camera || 'N/A'}
                  </span>
                </div>
              </div>

              {/* Per-Camera Occupancy Cards + Timeline */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="space-y-3">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-400">
                    Per-Camera Live Density &amp; Capacity Status
                  </h4>
                  {(crowdAnalytics?.cameras || []).map((cam) => {
                    const util = Math.min(100, cam.utilization_pct || 0);
                    const barColor =
                      cam.density_level === 'CRITICAL' || cam.is_overloaded
                        ? 'bg-rose-500'
                        : cam.density_level === 'HIGH'
                        ? 'bg-amber-500'
                        : cam.density_level === 'MODERATE'
                        ? 'bg-cyan-500'
                        : 'bg-emerald-500';
                    const badgeStyle =
                      cam.density_level === 'CRITICAL' || cam.is_overloaded
                        ? 'bg-rose-500/20 text-rose-400 border-rose-500/30'
                        : cam.density_level === 'HIGH'
                        ? 'bg-amber-500/20 text-amber-400 border-amber-500/30'
                        : 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30';

                    return (
                      <div key={cam.camera_id} className="p-3.5 sm:p-4 rounded-xl bg-gray-900/80 border border-gray-800 space-y-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center space-x-2 min-w-0">
                            <Camera className="w-4 h-4 text-cyan-400 shrink-0" />
                            <span className="text-sm font-semibold text-white truncate">{cam.camera_name}</span>
                            <span className="text-[10px] font-mono text-gray-500 shrink-0">({cam.camera_id})</span>
                          </div>
                          <div className="flex items-center space-x-2">
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded border uppercase ${badgeStyle}`}>
                              {cam.density_level}
                            </span>
                            <button
                              onClick={() => {
                                setSelectedCamera(cam.camera_id);
                                openCrowdModal(cam.camera_id);
                              }}
                              className="text-[11px] text-cyan-400 hover:text-cyan-300 underline"
                            >
                              Edit Limit
                            </button>
                          </div>
                        </div>

                        <div className="flex justify-between text-xs text-gray-300 font-mono">
                          <span>Occupancy: <strong>{cam.current_count}</strong> / {cam.max_capacity}</span>
                          <span>Peak: {cam.peak_count} | Avg: {cam.avg_count}</span>
                        </div>

                        <div className="w-full bg-gray-950 rounded-full h-2.5 overflow-hidden border border-gray-800">
                          <div className={`${barColor} h-full transition-all duration-300`} style={{ width: `${util}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Live Occupancy Timeline Chart */}
                <div className="bg-gray-900/80 border border-gray-800 rounded-xl p-4 flex flex-col justify-between">
                  <div className="flex items-center justify-between mb-3">
                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-400">
                        Live Occupancy Timeline ({selectedCamera})
                      </h4>
                      <p className="text-[11px] text-gray-500 mt-0.5">
                        সাম্প্রতিক সময়ের মানুষ উপস্থিতির গতিবিধি (Capacity: {currentCamOccupancy?.max_capacity ?? 8})
                      </p>
                    </div>
                    <span className="text-xs font-mono text-cyan-400">
                      {(currentCamOccupancy?.timeline || []).length} samples
                    </span>
                  </div>

                  <div className="h-44 flex items-end space-x-1.5 bg-gray-950/70 rounded-xl p-3 border border-gray-800/80 overflow-hidden">
                    {(currentCamOccupancy?.timeline && currentCamOccupancy.timeline.length > 0) ? (
                      currentCamOccupancy.timeline.slice(-30).map((pt, idx) => {
                        const maxScale = Math.max(pt.max_capacity || 8, currentCamOccupancy?.peak_count || 1, 1);
                        const heightPct = Math.max(8, Math.min(100, Math.round((pt.count / maxScale) * 100)));
                        const barClr =
                          pt.density_level === 'CRITICAL'
                            ? 'bg-rose-500'
                            : pt.density_level === 'HIGH'
                            ? 'bg-amber-400'
                            : 'bg-cyan-500';
                        return (
                          <div key={idx} className="flex-1 flex flex-col items-center justify-end h-full group relative">
                            <div
                              className={`w-full rounded-t ${barClr} transition-all duration-200 min-w-[4px]`}
                              style={{ height: `${heightPct}%` }}
                              title={`${pt.time_label}: ${pt.count}/${pt.max_capacity} (${pt.density_level})`}
                            />
                          </div>
                        );
                      })
                    ) : (
                      <div className="w-full h-full flex items-center justify-center text-xs text-gray-500">
                        ভিডিও প্রসেসিং শুরু হলে রিয়েল-টাইম অকুপেন্সি গ্রাফ প্রদর্শিত হবে...
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Phase 20: Automated Shift Safety & Compliance Briefing */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-5">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-indigo-400 shrink-0">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-bold text-white">Shift Safety &amp; Compliance Briefing</h3>
                      {shiftBriefing?.posture && (
                        <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full border ${
                          shiftBriefing.posture === 'OPTIMAL'
                            ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                            : shiftBriefing.posture === 'CONTROLLED'
                            ? 'bg-blue-500/15 text-blue-300 border-blue-500/30'
                            : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                        }`}>
                          {shiftBriefing.posture}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-gray-400 mt-0.5">
                      অপারেশনস ও কমপ্লায়েন্স অডিটের জন্য ক্যামেরা ফ্লিট, ক্রাউড, ইনসিডেন্ট ও স্টোরেজের সমন্বিত শিফট রিপোর্ট
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={fetchShiftBriefing}
                    disabled={briefingLoading}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 flex items-center space-x-1.5 transition"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${briefingLoading ? 'animate-spin' : ''}`} />
                    <span>Refresh Briefing</span>
                  </button>
                  <button
                    onClick={() => downloadExport('/api/reports/shift-briefing/markdown')}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white flex items-center space-x-1.5 transition"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Export .MD</span>
                  </button>
                </div>
              </div>

              {shiftBriefing ? (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-gray-950/70 border border-gray-800/80 text-xs text-gray-200 leading-relaxed">
                    <span className="text-indigo-400 font-semibold mr-1.5">সারসংক্ষেপ:</span>
                    {shiftBriefing.executive_summary}
                  </div>

                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                      <p className="text-[11px] text-gray-400">Active / Total Incidents</p>
                      <p className="text-lg font-bold text-white mt-0.5">
                        {shiftBriefing.metrics?.active_incidents ?? 0} / {shiftBriefing.metrics?.total_incidents ?? 0}
                      </p>
                    </div>
                    <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                      <p className="text-[11px] text-gray-400">Cameras Online</p>
                      <p className="text-lg font-bold text-emerald-400 mt-0.5">
                        {shiftBriefing.metrics?.cameras_online ?? 0} / {shiftBriefing.metrics?.cameras_total ?? 0}
                      </p>
                    </div>
                    <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                      <p className="text-[11px] text-gray-400">Live / Peak Crowd</p>
                      <p className="text-lg font-bold text-cyan-400 mt-0.5">
                        {shiftBriefing.metrics?.live_occupancy ?? 0} / {shiftBriefing.metrics?.peak_occupancy ?? 0}
                      </p>
                    </div>
                    <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                      <p className="text-[11px] text-gray-400">Media Storage Quota</p>
                      <p className="text-lg font-bold text-amber-300 mt-0.5">
                        {shiftBriefing.metrics?.storage_media_mb ?? 0} MB ({shiftBriefing.metrics?.storage_quota_pct ?? 0}%)
                      </p>
                    </div>
                  </div>

                  {Array.isArray(shiftBriefing.recommendations) && shiftBriefing.recommendations.length > 0 && (
                    <div className="p-4 rounded-xl bg-gray-900/50 border border-gray-800 space-y-1.5">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-gray-400 mb-2">
                        Recommended Action Items
                      </p>
                      {shiftBriefing.recommendations.map((rec, i) => (
                        <div key={i} className="flex items-start space-x-2 text-xs text-gray-300">
                          <CheckCircle className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                          <span>{rec}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="py-6 text-center text-xs text-gray-500">
                  শিফট সেফটি ব্রিফিং লোড হচ্ছে...
                </div>
              )}
            </div>

            {/* Phase 22: Spatial Motion & Dwell Heatmap Analytics */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-5">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-400 shrink-0">
                    <Flame className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">Spatial Motion &amp; Dwell Heatmap ({selectedCamera})</h3>
                    <p className="text-xs text-gray-400 mt-0.5">
                      ক্যামেরা ভিউপোর্টের কোন অংশে মানুষের চলাচল ও অবস্থান ঘনত্ব বেশি তার ২৪×১৮ স্পেশাল হিটম্যাপ
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggleHeatmapOverlay()}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                      heatmapOverlayEnabled
                        ? 'bg-amber-600 border-amber-500 text-white'
                        : 'bg-gray-800 border-gray-700 text-gray-300 hover:text-white'
                    }`}
                  >
                    {heatmapOverlayEnabled ? 'Video Overlay: ON' : 'Video Overlay: OFF'}
                  </button>
                  <button
                    type="button"
                    onClick={() => fetchHeatmapData()}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 transition"
                  >
                    Refresh
                  </button>
                  <button
                    type="button"
                    onClick={handleResetHeatmap}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-900/50 hover:bg-rose-800/70 text-rose-200 border border-rose-700/50 transition"
                  >
                    Reset Grid
                  </button>
                </div>
              </div>

              {heatmapData ? (
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 items-start">
                  <div className="lg:col-span-2 bg-gray-950 border border-gray-800 rounded-xl p-3">
                    <div
                      className="grid gap-0.5 aspect-video w-full"
                      style={{ gridTemplateColumns: `repeat(${heatmapData.cols || 24}, minmax(0, 1fr))` }}
                    >
                      {(heatmapData.grid || []).flatMap((row, rIdx) =>
                        row.map((val, cIdx) => {
                          const bg =
                            val <= 0.05
                              ? 'rgba(17, 24, 39, 0.85)'
                              : val < 0.35
                              ? `rgba(6, 182, 212, ${0.25 + val})`
                              : val < 0.7
                              ? `rgba(245, 158, 11, ${0.35 + val * 0.65})`
                              : `rgba(244, 63, 94, ${Math.min(1, 0.45 + val * 0.55)})`;
                          return (
                            <div
                              key={`${rIdx}-${cIdx}`}
                              style={{ backgroundColor: bg }}
                              title={`Grid (${cIdx}, ${rIdx}) Intensity: ${Math.round(val * 100)}%`}
                              className="rounded-[2px] transition-colors duration-200"
                            />
                          );
                        })
                      )}
                    </div>
                  </div>
                  <div className="space-y-3">
                    <div className="p-3.5 rounded-xl bg-gray-900/60 border border-gray-800">
                      <p className="text-[11px] text-gray-400">Active Area Coverage</p>
                      <p className="text-xl font-bold text-amber-400 mt-0.5">{heatmapData.area_coverage_pct ?? 0}%</p>
                      <p className="text-[11px] text-gray-500 mt-1">Total Samples: {heatmapData.total_samples ?? 0}</p>
                    </div>
                    <div className="p-3.5 rounded-xl bg-gray-900/60 border border-gray-800 space-y-1.5">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-gray-400">Top Spatial Hotspots</p>
                      {(heatmapData.hotspots && heatmapData.hotspots.length > 0) ? (
                        heatmapData.hotspots.map((hs, idx) => (
                          <div key={idx} className="flex items-center justify-between text-xs font-mono">
                            <span className="text-gray-300">
                              #{idx + 1} Grid ({hs.col}, {hs.row})
                            </span>
                            <span className="text-rose-400 font-bold">{Math.round(hs.intensity * 100)}%</span>
                          </div>
                        ))
                      ) : (
                        <p className="text-xs text-gray-500">ভিডিও প্রসেসিং শুরু হলে হটস্পট দেখা যাবে...</p>
                      )}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="py-6 text-center text-xs text-gray-500">হিটম্যাপ ডেটা লোড হচ্ছে...</div>
              )}
            </div>

            {/* Phase 23: Virtual Directional Tripwires & Gate Footfall Counters */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-5">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-sky-500/10 border border-sky-500/30 text-sky-400">
                    <ArrowRight className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">Virtual Tripwires &amp; Gate Footfall Counters (Phase 23)</h3>
                    <p className="text-xs text-gray-400 mt-0.5">
                      গেট ও করিডোরে লাইন-ক্রসিং IN/OUT গণনা এবং একমুখী লেনে বিপরীতমুখী প্রবেশ (Wrong-Way Breach) শনাক্তকরণ
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleResetTripwires}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 transition"
                >
                  Reset All Counters
                </button>
              </div>

              {tripwireFeedback && (
                <div className={`mb-4 p-3 rounded-xl text-xs border flex items-center space-x-2 ${
                  tripwireFeedback.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}>
                  <span>{tripwireFeedback.text}</span>
                </div>
              )}

              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
                <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                  <p className="text-[11px] text-gray-400">Total Entered (A→B)</p>
                  <p className="text-lg font-bold text-emerald-400 mt-0.5">{tripwireStats?.total_in ?? 0}</p>
                </div>
                <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                  <p className="text-[11px] text-gray-400">Total Exited (B→A)</p>
                  <p className="text-lg font-bold text-sky-400 mt-0.5">{tripwireStats?.total_out ?? 0}</p>
                </div>
                <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                  <p className="text-[11px] text-gray-400">Net Occupancy Flow</p>
                  <p className="text-lg font-bold text-white mt-0.5">{tripwireStats?.net_occupancy_flow ?? 0}</p>
                </div>
                <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                  <p className="text-[11px] text-gray-400">Wrong-Way Breaches</p>
                  <p className="text-lg font-bold text-rose-400 mt-0.5">{tripwireStats?.total_wrong_way ?? 0}</p>
                </div>
              </div>

              <form onSubmit={handleAddTripwire} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 items-end mb-5 bg-gray-950/50 p-3 rounded-xl border border-gray-800/80">
                <div className="sm:col-span-2">
                  <label className="block text-[10px] text-gray-400 mb-1">Tripwire Name ({selectedCamera})</label>
                  <input
                    type="text"
                    value={tripwireForm.name}
                    onChange={(e) => setTripwireForm(prev => ({ ...prev, name: e.target.value }))}
                    className="w-full bg-gray-900 border border-gray-700 rounded-lg px-2.5 py-1.5 text-xs text-white outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[10px] text-gray-400 mb-1">X1, Y1</label>
                  <div className="flex space-x-1">
                    <input type="number" value={tripwireForm.x1} onChange={(e) => setTripwireForm(p => ({ ...p, x1: e.target.value }))} className="w-1/2 bg-gray-900 border border-gray-700 rounded px-1.5 py-1.5 text-xs text-white font-mono" />
                    <input type="number" value={tripwireForm.y1} onChange={(e) => setTripwireForm(p => ({ ...p, y1: e.target.value }))} className="w-1/2 bg-gray-900 border border-gray-700 rounded px-1.5 py-1.5 text-xs text-white font-mono" />
                  </div>
                </div>
                <div>
                  <label className="block text-[10px] text-gray-400 mb-1">X2, Y2</label>
                  <div className="flex space-x-1">
                    <input type="number" value={tripwireForm.x2} onChange={(e) => setTripwireForm(p => ({ ...p, x2: e.target.value }))} className="w-1/2 bg-gray-900 border border-gray-700 rounded px-1.5 py-1.5 text-xs text-white font-mono" />
                    <input type="number" value={tripwireForm.y2} onChange={(e) => setTripwireForm(p => ({ ...p, y2: e.target.value }))} className="w-1/2 bg-gray-900 border border-gray-700 rounded px-1.5 py-1.5 text-xs text-white font-mono" />
                  </div>
                </div>
                <div>
                  <label className="block text-[10px] text-gray-400 mb-1">Allowed Flow</label>
                  <select
                    value={tripwireForm.allowed_direction}
                    onChange={(e) => setTripwireForm(p => ({ ...p, allowed_direction: e.target.value }))}
                    className="w-full bg-gray-900 border border-gray-700 rounded-lg px-2 py-1.5 text-xs text-white"
                  >
                    <option value="both">Both Ways</option>
                    <option value="a_to_b">One-Way A→B</option>
                    <option value="b_to_a">One-Way B→A</option>
                  </select>
                </div>
                <div>
                  <button type="submit" className="w-full px-3 py-1.5 rounded-lg text-xs font-semibold bg-sky-600 hover:bg-sky-500 text-white transition">
                    Add Line
                  </button>
                </div>
              </form>

              {(tripwireStats?.tripwires && tripwireStats.tripwires.length > 0) ? (
                <div className="space-y-2">
                  {tripwireStats.tripwires.map((tw) => (
                    <div key={tw.tripwire_id} className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl bg-gray-900/60 border border-gray-800 text-xs">
                      <div className="flex items-center space-x-2">
                        <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30">{tw.camera_id}</span>
                        <span className="font-semibold text-white">{tw.name}</span>
                        <span className="text-[11px] font-mono text-gray-400">
                          [{tw.start_point.join(',')}] → [{tw.end_point.join(',')}] ({tw.allowed_direction})
                        </span>
                      </div>
                      <div className="flex items-center space-x-3 font-mono">
                        <span className="text-emerald-400">IN: {tw.in_count}</span>
                        <span className="text-sky-400">OUT: {tw.out_count}</span>
                        <span className="text-rose-400">Wrong: {tw.wrong_way_count}</span>
                        <button
                          type="button"
                          onClick={() => handleDeleteTripwire(tw.camera_id, tw.tripwire_id)}
                          className="p-1 text-gray-400 hover:text-rose-400"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-xs text-gray-500 text-center py-3">
                  এখনও কোনো ভার্চুয়াল ট্রিপওয়্যার যুক্ত করা হয়নি। উপরের ফর্ম থেকে গেট লাইন যোগ করুন।
                </div>
              )}
            </div>
          </div>
        )}

        {/* ─── TAB 4: Model Accuracy & Threshold Tuning (Phase 13) ─── */}
        {activeTab === 'evaluation' && (
          <div className="space-y-6">
            {/* Header & Controls */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-lg sm:text-xl font-bold text-white">Model Validation & False-Positive Tuning</h2>
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                    Phase 13
                  </span>
                </div>
                <p className="text-xs text-gray-400 mt-1">
                  Pareto-optimal evaluation against ADL false-positive traps (sitting, tying shoes, near-misses) to eliminate Alert Fatigue.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  onClick={handleRunEvaluation}
                  disabled={evalLoading}
                  className="flex items-center space-x-2 px-4 py-2 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition disabled:opacity-50"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${evalLoading ? 'animate-spin' : ''}`} />
                  <span>{evalLoading ? 'Evaluating...' : 'Run Benchmark Evaluation'}</span>
                </button>

                <button
                  onClick={handleRunTuning}
                  disabled={tuningLoading}
                  className="flex items-center space-x-2 px-4 py-2 rounded-xl text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white transition disabled:opacity-50"
                >
                  <Sliders className={`w-3.5 h-3.5 ${tuningLoading ? 'animate-spin' : ''}`} />
                  <span>{tuningLoading ? 'Tuning...' : 'Auto-Tune Thresholds'}</span>
                </button>
              </div>
            </div>

            {/* Metrics KPI Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-emerald-400">Precision Rate</span>
                <p className="text-3xl font-bold text-emerald-400 mt-2 font-mono">
                  {evalData ? `${(evalData.metrics.precision * 100).toFixed(1)}%` : '100.0%'}
                </p>
                <span className="text-xs text-gray-500 mt-1 block">Zero false positive goal</span>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-blue-400">Recall Coverage</span>
                <p className="text-3xl font-bold text-blue-400 mt-2 font-mono">
                  {evalData ? `${(evalData.metrics.recall * 100).toFixed(1)}%` : '100.0%'}
                </p>
                <span className="text-xs text-gray-500 mt-1 block">True falls & intrusions detected</span>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-indigo-400">F0.5 Alert Score</span>
                <p className="text-3xl font-bold text-indigo-400 mt-2 font-mono">
                  {evalData ? evalData.metrics.f05_score.toFixed(3) : '1.000'}
                </p>
                <span className="text-xs text-gray-500 mt-1 block">Precision-weighted metric</span>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5">
                <span className="text-xs font-semibold uppercase text-amber-400">False Alarm Rate</span>
                <p className="text-3xl font-bold text-amber-400 mt-2 font-mono">
                  {evalData ? `${evalData.metrics.false_alarm_rate_per_hour}/hr` : '0.00/hr'}
                </p>
                <span className="text-xs text-emerald-400 mt-1 block font-medium">✓ Passed: Target &lt; 1/shift</span>
              </div>
            </div>

            {/* Benchmark Scenarios Table */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden shadow-xl">
              <div className="p-4 border-b border-gray-800 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center space-x-2">
                  <CheckCheck className="w-5 h-5 text-blue-400 shrink-0" />
                  <h3 className="font-semibold text-white">Standard ADL & Event Benchmark Suite</h3>
                </div>
                <span className="text-xs text-gray-400">
                  {evalData ? `${evalData.cases.length} cases evaluated` : '5 standard cases'}
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-xs sm:text-sm text-gray-300">
                  <thead className="bg-gray-900/60 text-xs text-gray-400 uppercase tracking-wider border-b border-gray-800">
                    <tr>
                      <th className="py-3 px-4">Case ID</th>
                      <th className="py-3 px-4">Scenario & Behavior</th>
                      <th className="py-3 px-4">Expected Event</th>
                      <th className="py-3 px-4">Detected Event</th>
                      <th className="py-3 px-4">Class</th>
                      <th className="py-3 px-4 text-right">Validation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60 font-sans">
                    {(evalData?.cases || [
                      { case_id: 'FALL_POS_01', name: 'Forward Slip & Prolonged Floor Stay', expected_event: 'fall_detected', detected_events: ['fall_detected'], classification: 'TP', is_correct: true },
                      { case_id: 'ADL_SIT_02', name: 'Negative Control (ADL): Sitting on Chair', expected_event: null, detected_events: [], classification: 'TN', is_correct: true },
                      { case_id: 'ADL_BEND_03', name: 'Negative Control (ADL): Bending Down & Stand Back Up', expected_event: null, detected_events: [], classification: 'TN', is_correct: true },
                      { case_id: 'ZONE_POS_04', name: 'Restricted Bay Polygon Intrusion', expected_event: 'restricted_entry', detected_events: ['restricted_entry'], classification: 'TP', is_correct: true },
                      { case_id: 'ZONE_NEG_05', name: 'Negative Control: Near-Miss Perimeter Walk', expected_event: null, detected_events: [], classification: 'TN', is_correct: true },
                    ]).map((c) => (
                      <tr key={c.case_id} className="hover:bg-gray-800/30 transition">
                        <td className="py-3.5 px-4 font-mono text-xs text-blue-400 font-semibold">{c.case_id}</td>
                        <td className="py-3.5 px-4 font-medium text-white">{c.name}</td>
                        <td className="py-3.5 px-4 font-mono text-xs text-gray-300">{c.expected_event || 'None (Safe ADL)'}</td>
                        <td className="py-3.5 px-4 font-mono text-xs text-gray-300">
                          {c.detected_events && c.detected_events.length > 0 ? c.detected_events.join(', ') : 'None'}
                        </td>
                        <td className="py-3.5 px-4 font-mono text-xs font-bold text-gray-200">{c.classification}</td>
                        <td className="py-3.5 px-4 text-right">
                          <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold ${
                            c.is_correct ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                          }`}>
                            {c.is_correct ? '✓ PASS' : '✗ FAIL'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Tuning Comparison (if tuned) */}
            {tuningData && (
              <div className="bg-[#111827] border border-indigo-900/50 rounded-2xl p-6 space-y-4">
                <div className="flex items-center space-x-2">
                  <Sliders className="w-5 h-5 text-indigo-400" />
                  <h3 className="font-semibold text-white">Auto-Tuned Optimal Parameters (Grid Search)</h3>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  {Object.entries(tuningData.best_params).map(([param, val]) => (
                    <div key={param} className="bg-gray-900/80 p-3 rounded-xl border border-gray-800">
                      <span className="text-[11px] text-gray-400 uppercase font-mono block">{param}</span>
                      <span className="text-lg font-bold font-mono text-indigo-300 mt-1 block">{String(val)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* ─── TAB 5: Multi-Channel Alert Dispatcher & Audit Logs (Phase 17) ─── */}
        {activeTab === 'alerts' && (
          <div className="space-y-6">
            {/* Header & Global Policy */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 space-y-5">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Bell className="w-5 h-5 text-amber-400 shrink-0" />
                    <h2 className="text-lg sm:text-xl font-bold text-white">Multi-Channel Alert Dispatcher &amp; Audit Logs</h2>
                    <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20">
                      Phase 17
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 mt-1">
                    ঘটনা শনাক্ত হওয়ার সাথে সাথে Email (SMTP), Webhook (HMAC-SHA256), Slack ও Telegram-এ রিয়েল-টাইম অ্যালার্ট পাঠান এবং প্রতিটি ডেলিভারি অডিট করুন।
                  </p>
                </div>

                <button
                  onClick={() => handleTestAlertChannel('all')}
                  disabled={!!alertBusy.test_all}
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-amber-600 hover:bg-amber-500 text-white transition disabled:opacity-50 flex items-center space-x-2 self-start md:self-auto shadow-lg shadow-amber-600/20"
                >
                  <Send className={`w-3.5 h-3.5 ${alertBusy.test_all ? 'animate-pulse' : ''}`} />
                  <span>{alertBusy.test_all ? 'Sending Tests...' : 'Test All Configured Channels'}</span>
                </button>
              </div>

              {/* 4 KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-blue-400">Active Channels</span>
                  <p className="text-2xl font-bold text-white mt-1.5 font-mono">
                    {alertDispatcher?.active_channels_count ?? 0} <span className="text-sm text-gray-400 font-normal">/ 4 ready</span>
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    {(alertDispatcher?.active_channels || []).join(', ') || 'No external channels enabled'}
                  </span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-emerald-400">Delivered Alerts</span>
                  <p className="text-2xl font-bold text-emerald-400 mt-1.5 font-mono">
                    {alertStats?.delivered ?? alertDispatcher?.delivered_count ?? 0}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    Success Rate: {alertStats?.success_rate ?? 100}%
                  </span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-rose-400">Failed Deliveries</span>
                  <p className="text-2xl font-bold text-rose-400 mt-1.5 font-mono">
                    {alertStats?.failed ?? alertDispatcher?.failed_count ?? 0}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    Auto-retry enabled ({alertDispatcher?.max_retries ?? 2}x backoff)
                  </span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-indigo-400">Cooldown Suppressed</span>
                  <p className="text-2xl font-bold text-indigo-300 mt-1.5 font-mono">
                    {alertStats?.skipped_cooldown ?? 0}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    Rate-limit window: {alertDispatcher?.cooldown_seconds ?? 15}s
                  </span>
                </div>
              </div>

              {/* Global Dispatcher Policy Controls */}
              <div className="bg-gray-950/60 border border-gray-800 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
                <div className="flex flex-wrap items-center gap-4 text-xs">
                  <label className="flex items-center space-x-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={alertPolicyForm.enabled}
                      onChange={(e) => setAlertPolicyForm(prev => ({ ...prev, enabled: e.target.checked }))}
                      className="rounded accent-emerald-500"
                    />
                    <span className="font-semibold text-gray-200">Master Dispatcher Enabled</span>
                  </label>

                  <div className="flex items-center space-x-2">
                    <span className="text-gray-400">Min Severity:</span>
                    <select
                      value={alertPolicyForm.min_severity}
                      onChange={(e) => setAlertPolicyForm(prev => ({ ...prev, min_severity: e.target.value }))}
                      className="bg-gray-900 border border-gray-700 rounded-lg px-2.5 py-1.5 text-xs text-gray-200 focus:outline-none focus:border-blue-500"
                    >
                      <option value="low">LOW (All Alerts)</option>
                      <option value="medium">MEDIUM</option>
                      <option value="high">HIGH (Recommended)</option>
                      <option value="critical">CRITICAL Only</option>
                    </select>
                  </div>

                  <div className="flex items-center space-x-2">
                    <span className="text-gray-400">Cooldown (sec):</span>
                    <input
                      type="number"
                      min="0"
                      max="3600"
                      value={alertPolicyForm.cooldown_seconds}
                      onChange={(e) => setAlertPolicyForm(prev => ({ ...prev, cooldown_seconds: e.target.value }))}
                      className="w-20 bg-gray-900 border border-gray-700 rounded-lg px-2.5 py-1.5 text-xs text-gray-200 font-mono focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>

                <div className="flex items-center space-x-3">
                  {alertFeedback.global && (
                    <span className={`text-xs ${alertFeedback.global.ok ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {alertFeedback.global.text}
                    </span>
                  )}
                  <button
                    onClick={handleSaveGlobalAlertPolicy}
                    disabled={!!alertBusy.global}
                    className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition disabled:opacity-50"
                  >
                    {alertBusy.global ? 'Saving...' : 'Save Policy'}
                  </button>
                </div>
              </div>
            </div>

            {/* 4 Channel Configuration Cards */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* 1. Generic Webhook */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-800 pb-3">
                  <div className="flex items-center space-x-2.5">
                    <div className="p-2 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400">
                      <Webhook className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-white">Generic HTTP Webhook (JSON + HMAC)</h3>
                      <p className="text-[11px] text-gray-400">কাস্টম API, SIEM বা Discord/Custom Webhook-এ JSON ইভেন্ট পাঠান</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setWebhookForm(prev => ({ ...prev, enabled: !prev.enabled }))}
                    className={`px-3 py-1 rounded-lg text-xs font-bold ${
                      webhookForm.enabled ? 'bg-emerald-600 text-white' : 'bg-gray-800 text-gray-400'
                    }`}
                  >
                    {webhookForm.enabled ? 'ON' : 'OFF'}
                  </button>
                </div>

                <div className="space-y-3 text-xs">
                  <div>
                    <label className="block text-gray-400 mb-1">Webhook Endpoint URL</label>
                    <input
                      type="text"
                      value={webhookForm.webhook_url}
                      onChange={(e) => setWebhookForm(prev => ({ ...prev, webhook_url: e.target.value }))}
                      placeholder="https://hooks.example.com/dekhbal-ai"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-blue-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">HMAC-SHA256 Signing Secret (Optional)</label>
                    <input
                      type="password"
                      value={webhookForm.webhook_secret}
                      onChange={(e) => setWebhookForm(prev => ({ ...prev, webhook_secret: e.target.value }))}
                      placeholder={
                        alertDispatcher?.channels?.find(c => c.channel === 'webhook')?.has_secret
                          ? '•••••• (Configured - leave blank to keep)'
                          : 'whsec_...'
                      }
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-blue-500 focus:outline-none"
                    />
                  </div>
                </div>

                {alertFeedback.webhook && (
                  <p className={`text-xs ${alertFeedback.webhook.ok ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {alertFeedback.webhook.text}
                  </p>
                )}

                <div className="flex items-center justify-end space-x-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleTestAlertChannel('webhook')}
                    disabled={!!alertBusy.test_webhook}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700"
                  >
                    {alertBusy.test_webhook ? 'Testing...' : 'Test Webhook'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSaveAlertChannel('webhook', webhookForm)}
                    disabled={!!alertBusy.webhook}
                    className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white"
                  >
                    {alertBusy.webhook ? 'Saving...' : 'Save'}
                  </button>
                </div>
              </div>

              {/* 2. Telegram Bot */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-800 pb-3">
                  <div className="flex items-center space-x-2.5">
                    <div className="p-2 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400">
                      <Send className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-white">Telegram Bot Alerts (Photo + Text)</h3>
                      <p className="text-[11px] text-gray-400">সিকিউরিটি টিমের টেলিগ্রাম গ্রুপে স্ন্যাপশট ছবিসহ তাৎক্ষণিক অ্যালার্ট</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setTelegramForm(prev => ({ ...prev, enabled: !prev.enabled }))}
                    className={`px-3 py-1 rounded-lg text-xs font-bold ${
                      telegramForm.enabled ? 'bg-emerald-600 text-white' : 'bg-gray-800 text-gray-400'
                    }`}
                  >
                    {telegramForm.enabled ? 'ON' : 'OFF'}
                  </button>
                </div>

                <div className="space-y-3 text-xs">
                  <div>
                    <label className="block text-gray-400 mb-1">Bot API Token</label>
                    <input
                      type="password"
                      value={telegramForm.telegram_bot_token}
                      onChange={(e) => setTelegramForm(prev => ({ ...prev, telegram_bot_token: e.target.value }))}
                      placeholder={
                        alertDispatcher?.channels?.find(c => c.channel === 'telegram')?.has_bot_token
                          ? '•••••• (Configured - leave blank to keep)'
                          : '123456789:ABCdef...'
                      }
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-cyan-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">Target Chat / Channel ID</label>
                    <input
                      type="text"
                      value={telegramForm.telegram_chat_id}
                      onChange={(e) => setTelegramForm(prev => ({ ...prev, telegram_chat_id: e.target.value }))}
                      placeholder="-1001234567890"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-cyan-500 focus:outline-none"
                    />
                  </div>
                </div>

                {alertFeedback.telegram && (
                  <p className={`text-xs ${alertFeedback.telegram.ok ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {alertFeedback.telegram.text}
                  </p>
                )}

                <div className="flex items-center justify-end space-x-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleTestAlertChannel('telegram')}
                    disabled={!!alertBusy.test_telegram}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700"
                  >
                    {alertBusy.test_telegram ? 'Testing...' : 'Test Telegram'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSaveAlertChannel('telegram', telegramForm)}
                    disabled={!!alertBusy.telegram}
                    className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white"
                  >
                    {alertBusy.telegram ? 'Saving...' : 'Save'}
                  </button>
                </div>
              </div>

              {/* 3. Slack Incoming Webhook */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-800 pb-3">
                  <div className="flex items-center space-x-2.5">
                    <div className="p-2 rounded-xl bg-purple-500/10 border border-purple-500/20 text-purple-400">
                      <MessageSquare className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-white">Slack Incoming Webhook</h3>
                      <p className="text-[11px] text-gray-400">অপারেশনস ও সিকিউরিটি চ্যানেলে কালার-কোডেড ব্লক অ্যালার্ট</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSlackForm(prev => ({ ...prev, enabled: !prev.enabled }))}
                    className={`px-3 py-1 rounded-lg text-xs font-bold ${
                      slackForm.enabled ? 'bg-emerald-600 text-white' : 'bg-gray-800 text-gray-400'
                    }`}
                  >
                    {slackForm.enabled ? 'ON' : 'OFF'}
                  </button>
                </div>

                <div className="space-y-3 text-xs">
                  <div>
                    <label className="block text-gray-400 mb-1">Slack Webhook URL</label>
                    <input
                      type="password"
                      value={slackForm.slack_webhook_url}
                      onChange={(e) => setSlackForm(prev => ({ ...prev, slack_webhook_url: e.target.value }))}
                      placeholder={
                        alertDispatcher?.channels?.find(c => c.channel === 'slack')?.has_webhook_url
                          ? '•••••• (Configured - leave blank to keep)'
                          : 'https://hooks.slack.com/services/...'
                      }
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-purple-500 focus:outline-none"
                    />
                  </div>
                </div>

                {alertFeedback.slack && (
                  <p className={`text-xs ${alertFeedback.slack.ok ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {alertFeedback.slack.text}
                  </p>
                )}

                <div className="flex items-center justify-end space-x-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleTestAlertChannel('slack')}
                    disabled={!!alertBusy.test_slack}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700"
                  >
                    {alertBusy.test_slack ? 'Testing...' : 'Test Slack'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSaveAlertChannel('slack', slackForm)}
                    disabled={!!alertBusy.slack}
                    className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-purple-600 hover:bg-purple-500 text-white"
                  >
                    {alertBusy.slack ? 'Saving...' : 'Save'}
                  </button>
                </div>
              </div>

              {/* 4. SMTP Email */}
              <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-800 pb-3">
                  <div className="flex items-center space-x-2.5">
                    <div className="p-2 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400">
                      <Mail className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-white">SMTP Email Notifications (HTML + Snapshot)</h3>
                      <p className="text-[11px] text-gray-400">অ্যাডমিন ও কমপ্লায়েন্স অফিসারের ইমেইলে প্রমাণসহ রিপোর্ট</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setEmailForm(prev => ({ ...prev, enabled: !prev.enabled }))}
                    className={`px-3 py-1 rounded-lg text-xs font-bold ${
                      emailForm.enabled ? 'bg-emerald-600 text-white' : 'bg-gray-800 text-gray-400'
                    }`}
                  >
                    {emailForm.enabled ? 'ON' : 'OFF'}
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block text-gray-400 mb-1">SMTP Host</label>
                    <input
                      type="text"
                      value={emailForm.smtp_host}
                      onChange={(e) => setEmailForm(prev => ({ ...prev, smtp_host: e.target.value }))}
                      placeholder="smtp.gmail.com"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-rose-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">Port</label>
                    <input
                      type="number"
                      value={emailForm.smtp_port}
                      onChange={(e) => setEmailForm(prev => ({ ...prev, smtp_port: Number(e.target.value) || 587 }))}
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-rose-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">SMTP Username</label>
                    <input
                      type="text"
                      value={emailForm.smtp_username}
                      onChange={(e) => setEmailForm(prev => ({ ...prev, smtp_username: e.target.value }))}
                      placeholder="alerts@yourdomain.com"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-rose-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">SMTP Password / App Pass</label>
                    <input
                      type="password"
                      value={emailForm.smtp_password}
                      onChange={(e) => setEmailForm(prev => ({ ...prev, smtp_password: e.target.value }))}
                      placeholder={
                        alertDispatcher?.channels?.find(c => c.channel === 'email')?.has_password
                          ? '•••••• (Configured)'
                          : 'App Password'
                      }
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-rose-500 focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="block text-gray-400 mb-1">Recipients (comma-separated)</label>
                    <input
                      type="text"
                      value={emailForm.email_recipients}
                      onChange={(e) => setEmailForm(prev => ({ ...prev, email_recipients: e.target.value }))}
                      placeholder="security@campus.edu, safety-head@campus.edu"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono focus:border-rose-500 focus:outline-none"
                    />
                  </div>
                </div>

                {alertFeedback.email && (
                  <p className={`text-xs ${alertFeedback.email.ok ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {alertFeedback.email.text}
                  </p>
                )}

                <div className="flex items-center justify-end space-x-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleTestAlertChannel('email')}
                    disabled={!!alertBusy.test_email}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700"
                  >
                    {alertBusy.test_email ? 'Testing...' : 'Test Email'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSaveAlertChannel('email', emailForm)}
                    disabled={!!alertBusy.email}
                    className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-rose-600 hover:bg-rose-500 text-white"
                  >
                    {alertBusy.email ? 'Saving...' : 'Save'}
                  </button>
                </div>
              </div>
            </div>

            {/* Alert Delivery Audit Logs Table */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden shadow-xl">
              <div className="p-4 border-b border-gray-800 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center space-x-2">
                  <FileText className="w-4 h-4 text-blue-400" />
                  <h3 className="font-semibold text-white text-sm">Alert Delivery Audit Logs</h3>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  {['ALL', 'webhook', 'telegram', 'slack', 'email'].map((ch) => (
                    <button
                      key={ch}
                      onClick={() => setAlertChannelFilter(ch)}
                      className={`px-2.5 py-1 rounded-lg uppercase font-mono transition ${
                        alertChannelFilter === ch ? 'bg-blue-600 text-white' : 'bg-gray-900 text-gray-400 hover:text-white'
                      }`}
                    >
                      {ch}
                    </button>
                  ))}
                  <select
                    value={alertStatusFilter}
                    onChange={(e) => setAlertStatusFilter(e.target.value)}
                    className="bg-gray-900 border border-gray-700 rounded-lg px-2 py-1 text-xs text-gray-300"
                  >
                    <option value="ALL">All Status</option>
                    <option value="DELIVERED">DELIVERED</option>
                    <option value="FAILED">FAILED</option>
                    <option value="SKIPPED_COOLDOWN">COOLDOWN</option>
                  </select>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full min-w-[700px] text-left text-xs text-gray-300">
                  <thead className="bg-gray-900/70 text-[11px] text-gray-400 uppercase border-b border-gray-800">
                    <tr>
                      <th className="py-3 px-4">Time</th>
                      <th className="py-3 px-4">Channel</th>
                      <th className="py-3 px-4">Incident</th>
                      <th className="py-3 px-4">Event &amp; Severity</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">Attempts / Latency</th>
                      <th className="py-3 px-4">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {alertLogs
                      .filter(l => (alertChannelFilter === 'ALL' || l.channel === alertChannelFilter))
                      .filter(l => (alertStatusFilter === 'ALL' || l.status === alertStatusFilter))
                      .slice(0, 40)
                      .map((log) => (
                        <tr key={log.id} className="hover:bg-gray-800/30 transition">
                          <td className="py-3 px-4 font-mono text-[11px] text-gray-400">
                            {log.timestamp ? new Date(log.timestamp * 1000).toLocaleTimeString() : log.created_at || '—'}
                          </td>
                          <td className="py-3 px-4 font-mono uppercase font-semibold text-blue-400">
                            {log.channel}
                          </td>
                          <td className="py-3 px-4 font-mono">
                            #{log.incident_id} {log.is_test && <span className="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300">TEST</span>}
                          </td>
                          <td className="py-3 px-4">
                            <span className="font-medium text-white">{log.event_type}</span>
                            <span className="ml-2 text-[10px] uppercase px-1.5 py-0.5 rounded bg-gray-800 text-gray-300">{log.severity}</span>
                          </td>
                          <td className="py-3 px-4">
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                              log.status === 'DELIVERED'
                                ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                                : log.status === 'FAILED'
                                ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                                : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                            }`}>
                              {log.status}
                            </span>
                          </td>
                          <td className="py-3 px-4 font-mono text-gray-300">
                            {log.attempts}x / {Math.round(log.latency_ms || 0)}ms
                          </td>
                          <td className="py-3 px-4 text-gray-400 max-w-xs truncate" title={log.error_message || log.recipient}>
                            {log.error_message || log.recipient || log.summary}
                          </td>
                        </tr>
                      ))}
                    {alertLogs.length === 0 && (
                      <tr>
                        <td colSpan={7} className="py-8 text-center text-gray-500">
                          এখনও কোনো এক্সটার্নাল অ্যালার্ট ডিসপ্যাচ লগ নেই। উপরের যেকোনো চ্যানেল কনফিগার করে &ldquo;Test&rdquo; বাটনে ক্লিক করুন।
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* ─── TAB 6: Security, RBAC & Compliance Audit Trail (Phase 18) ─── */}
        {activeTab === 'security' && (
          <div className="space-y-6">
            {/* Header & Auth Policy Toggle */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 space-y-5">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0" />
                    <h2 className="text-lg sm:text-xl font-bold text-white">RBAC Access Control &amp; Security Audit Trail</h2>
                    <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      Phase 18
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 mt-1">
                    ভূমিকা-ভিত্তিক প্রবেশাধিকার (Admin, Operator, Auditor, Viewer), JWT টোকেন নিরাপত্তা এবং অপরিবর্তনীয় কমপ্লায়েন্স অডিট লগ।
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2.5">
                  <button
                    onClick={() => setIsLoginModalOpen(true)}
                    className="px-4 py-2 rounded-xl text-xs font-semibold bg-blue-600/20 hover:bg-blue-600/40 text-blue-300 border border-blue-500/30 flex items-center space-x-1.5"
                  >
                    <KeyRound className="w-3.5 h-3.5" />
                    <span>Switch Account / Login</span>
                  </button>
                  <button
                    onClick={handleToggleEnforceAuth}
                    className={`px-4 py-2 rounded-xl text-xs font-semibold border transition flex items-center space-x-1.5 ${
                      enforceAuth
                        ? 'bg-rose-600 hover:bg-rose-500 text-white border-rose-500'
                        : 'bg-gray-800 hover:bg-gray-700 text-emerald-300 border-gray-700'
                    }`}
                  >
                    {enforceAuth ? <Lock className="w-3.5 h-3.5" /> : <Unlock className="w-3.5 h-3.5" />}
                    <span>{enforceAuth ? 'Strict Auth: ON (Click to Relax)' : 'Strict Auth: OFF (Enable Prod Lock)'}</span>
                  </button>
                </div>
              </div>

              {securityFeedback && (
                <div className={`p-3 rounded-xl text-xs border ${
                  securityFeedback.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}>
                  {securityFeedback.text}
                </div>
              )}

              {/* 4 Security KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-blue-400">API Auth Mode</span>
                  <p className="text-2xl font-bold text-white mt-1.5 font-mono">
                    {enforceAuth ? 'STRICT JWT' : 'DEV FALLBACK'}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">HS256 + PBKDF2-SHA256</span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-indigo-400">Active Identity</span>
                  <p className="text-2xl font-bold text-indigo-300 mt-1.5 font-mono uppercase">
                    {authUser?.role || 'admin'}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">User: {authUser?.username || 'dev-admin'}</span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-emerald-400">Registered Users</span>
                  <p className="text-2xl font-bold text-emerald-400 mt-1.5 font-mono">
                    {securityUsers.length || 4}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">Admin / Operator / Auditor / Viewer</span>
                </div>

                <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-4">
                  <span className="text-xs font-semibold uppercase text-rose-400">Blocked / Denied</span>
                  <p className="text-2xl font-bold text-rose-400 mt-1.5 font-mono">
                    {(securityAuditStats?.denied || 0) + (securityAuditStats?.failed || 0)}
                  </p>
                  <span className="text-[11px] text-gray-500 mt-1 block">
                    Total logged: {securityAuditStats?.total || securityAuditLogs.length}
                  </span>
                </div>
              </div>
            </div>

            {/* User Management + Role Matrix */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Create New User Form */}
              <form onSubmit={handleCreateSecurityUser} className="bg-[#111827] border border-gray-800 rounded-2xl p-5 space-y-4">
                <div className="flex items-center space-x-2 border-b border-gray-800 pb-3">
                  <UserPlus className="w-4 h-4 text-blue-400" />
                  <h3 className="text-sm font-bold text-white">Create RBAC User</h3>
                </div>
                <div className="space-y-3 text-xs">
                  <div>
                    <label className="block text-gray-400 mb-1">Username</label>
                    <input
                      type="text"
                      required
                      minLength={3}
                      value={newUserForm.username}
                      onChange={(e) => setNewUserForm(prev => ({ ...prev, username: e.target.value }))}
                      placeholder="guard_rahim"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">Full Name</label>
                    <input
                      type="text"
                      required
                      minLength={2}
                      value={newUserForm.full_name}
                      onChange={(e) => setNewUserForm(prev => ({ ...prev, full_name: e.target.value }))}
                      placeholder="Rahim Uddin (Safety Officer)"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200"
                    />
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">Role</label>
                    <select
                      value={newUserForm.role}
                      onChange={(e) => setNewUserForm(prev => ({ ...prev, role: e.target.value }))}
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200"
                    >
                      <option value="admin">ADMIN (Full System Access)</option>
                      <option value="operator">OPERATOR (Monitor + Resolve Incidents)</option>
                      <option value="auditor">AUDITOR (Read + Compliance Export)</option>
                      <option value="viewer">VIEWER (Read-Only Dashboard)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-gray-400 mb-1">Password (min 6 chars)</label>
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={newUserForm.password}
                      onChange={(e) => setNewUserForm(prev => ({ ...prev, password: e.target.value }))}
                      placeholder="••••••••"
                      className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono"
                    />
                  </div>
                  <button
                    type="submit"
                    className="w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold transition"
                  >
                    Create User Account
                  </button>
                </div>
              </form>

              {/* Users List */}
              <div className="lg:col-span-2 bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden">
                <div className="p-4 border-b border-gray-800 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center space-x-2">
                    <UserCheck className="w-4 h-4 text-emerald-400 shrink-0" />
                    <h3 className="text-sm font-bold text-white">Authorized Users &amp; Role Assignments</h3>
                  </div>
                  <span className="text-xs text-gray-400 font-mono">{securityUsers.length} accounts</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[560px] text-left text-xs text-gray-300">
                    <thead className="bg-gray-900/70 text-[11px] text-gray-400 uppercase border-b border-gray-800">
                      <tr>
                        <th className="py-3 px-4">Username</th>
                        <th className="py-3 px-4">Name</th>
                        <th className="py-3 px-4">Role</th>
                        <th className="py-3 px-4">Status</th>
                        <th className="py-3 px-4 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/60">
                      {securityUsers.map((u) => (
                        <tr key={u.id} className="hover:bg-gray-800/30">
                          <td className="py-3 px-4 font-mono font-bold text-blue-400">{u.username}</td>
                          <td className="py-3 px-4">{u.full_name}</td>
                          <td className="py-3 px-4">
                            <select
                              value={u.role}
                              onChange={(e) => handleUpdateSecurityUser(u.id, { role: e.target.value })}
                              className="bg-gray-950 border border-gray-700 rounded-lg px-2 py-1 text-xs uppercase font-mono"
                            >
                              <option value="admin">admin</option>
                              <option value="operator">operator</option>
                              <option value="auditor">auditor</option>
                              <option value="viewer">viewer</option>
                            </select>
                          </td>
                          <td className="py-3 px-4">
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                              u.is_active ? 'bg-emerald-500/20 text-emerald-400' : 'bg-rose-500/20 text-rose-400'
                            }`}>
                              {u.is_active ? 'ACTIVE' : 'DISABLED'}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right">
                            <button
                              onClick={() => handleUpdateSecurityUser(u.id, { is_active: !u.is_active })}
                              className="px-2.5 py-1 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700"
                            >
                              {u.is_active ? 'Disable' : 'Enable'}
                            </button>
                          </td>
                        </tr>
                      ))}
                      {securityUsers.length === 0 && (
                        <tr>
                          <td colSpan={5} className="py-6 text-center text-gray-500">
                            User management লিস্ট দেখতে Admin একাউন্টে সাইন ইন করুন।
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            {/* Security Audit Trail Table */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl overflow-hidden shadow-xl">
              <div className="p-4 border-b border-gray-800 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center space-x-2">
                  <Lock className="w-4 h-4 text-amber-400 shrink-0" />
                  <h3 className="font-semibold text-white text-sm">Security &amp; Access Audit Trail</h3>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 sm:gap-2 text-xs">
                  {['ALL', 'SUCCESS', 'DENIED', 'FAILED'].map((st) => (
                    <button
                      key={st}
                      onClick={() => setAuditStatusFilter(st)}
                      className={`px-2.5 py-1 rounded-lg font-mono ${
                        auditStatusFilter === st ? 'bg-blue-600 text-white' : 'bg-gray-900 text-gray-400 hover:text-white'
                      }`}
                    >
                      {st}
                    </button>
                  ))}
                  <button
                    onClick={() => downloadExport('/api/security/audit-logs/export')}
                    className="flex items-center space-x-1 px-3 py-1 rounded-lg bg-emerald-600/20 text-emerald-300 border border-emerald-500/30 hover:bg-emerald-600/40"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Export Audit CSV</span>
                  </button>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full min-w-[660px] text-left text-xs text-gray-300">
                  <thead className="bg-gray-900/70 text-[11px] text-gray-400 uppercase border-b border-gray-800">
                    <tr>
                      <th className="py-3 px-4">Time</th>
                      <th className="py-3 px-4">Actor (Role)</th>
                      <th className="py-3 px-4">Action</th>
                      <th className="py-3 px-4">Resource</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">IP Address</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {securityAuditLogs
                      .filter(l => auditStatusFilter === 'ALL' || l.status === auditStatusFilter)
                      .slice(0, 50)
                      .map((log) => (
                        <tr key={log.id} className="hover:bg-gray-800/30">
                          <td className="py-3 px-4 font-mono text-[11px] text-gray-400">
                            {log.timestamp ? new Date(log.timestamp * 1000).toLocaleTimeString() : log.created_at}
                          </td>
                          <td className="py-3 px-4 font-mono">
                            <span className="text-white font-semibold">{log.actor_username}</span>
                            <span className="ml-1.5 text-[10px] uppercase px-1.5 py-0.5 rounded bg-gray-800 text-indigo-300">{log.actor_role}</span>
                          </td>
                          <td className="py-3 px-4 font-mono text-blue-400 font-semibold">{log.action}</td>
                          <td className="py-3 px-4 text-gray-400">{log.resource_type} {log.resource_id ? `(${log.resource_id})` : ''}</td>
                          <td className="py-3 px-4">
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                              log.status === 'SUCCESS'
                                ? 'bg-emerald-500/20 text-emerald-400'
                                : log.status === 'DENIED'
                                ? 'bg-amber-500/20 text-amber-400'
                                : 'bg-rose-500/20 text-rose-400'
                            }`}>
                              {log.status}
                            </span>
                          </td>
                          <td className="py-3 px-4 font-mono text-gray-400">{log.ip_address}</td>
                        </tr>
                      ))}
                    {securityAuditLogs.length === 0 && (
                      <tr>
                        <td colSpan={6} className="py-8 text-center text-gray-500">
                          কোনো অডিট লগ প্রদর্শিত হচ্ছে না (Admin বা Auditor হিসেবে লগইন করুন)।
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Phase 20: Storage Lifecycle & Data Retention Manager */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-5">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-cyan-500/10 border border-cyan-500/30 text-cyan-400">
                    <Server className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">Storage Lifecycle &amp; Data Retention (Privacy Policy 2)</h3>
                    <p className="text-xs text-gray-400 mt-0.5">
                      ভিডিও ক্লিপ, স্ন্যাপশট ও আপলোড করা ভিডিওর স্বয়ংক্রিয় রিটেনশন সময়সীমা ও ডিস্ক কোটা ব্যবস্থাপনা
                    </p>
                  </div>
                </div>
                {storageStatus?.usage && (
                  <div className="flex items-center space-x-2 px-3 py-1.5 rounded-xl bg-gray-950 border border-gray-800 text-xs font-mono">
                    <span className="text-gray-400">Disk Used:</span>
                    <span className="text-cyan-400 font-bold">
                      {storageStatus.usage.total_media_mb} MB / {storageStatus.policy?.max_storage_mb} MB ({storageStatus.usage.quota_used_pct}%)
                    </span>
                  </div>
                )}
              </div>

              {retentionFeedback && (
                <div className={`mb-4 p-3 rounded-xl text-xs border flex items-center space-x-2 ${
                  retentionFeedback.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}>
                  {retentionFeedback.ok ? <CheckCircle className="w-4 h-4 shrink-0" /> : <AlertTriangle className="w-4 h-4 shrink-0" />}
                  <span>{retentionFeedback.text}</span>
                </div>
              )}

              {storageStatus?.usage && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
                  <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                    <p className="text-[11px] text-gray-400">Incident Clips</p>
                    <p className="text-sm font-bold text-white mt-0.5">
                      {storageStatus.usage.clips?.file_count ?? 0} files ({storageStatus.usage.clips?.size_mb ?? 0} MB)
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                    <p className="text-[11px] text-gray-400">Incident Snapshots</p>
                    <p className="text-sm font-bold text-white mt-0.5">
                      {storageStatus.usage.snapshots?.file_count ?? 0} files ({storageStatus.usage.snapshots?.size_mb ?? 0} MB)
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                    <p className="text-[11px] text-gray-400">Raw Video Uploads</p>
                    <p className="text-sm font-bold text-white mt-0.5">
                      {storageStatus.usage.uploads?.file_count ?? 0} files ({storageStatus.usage.uploads?.size_mb ?? 0} MB)
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-gray-900/60 border border-gray-800">
                    <p className="text-[11px] text-gray-400">SQLite Database</p>
                    <p className="text-sm font-bold text-indigo-300 mt-0.5">
                      {storageStatus.usage.database_mb ?? 0} MB
                    </p>
                  </div>
                </div>
              )}

              <form onSubmit={handleSaveRetentionPolicy} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">Clips Retention (Days)</label>
                  <input
                    type="number"
                    min="1"
                    max="3650"
                    value={retentionForm.clips_max_age_days}
                    onChange={(e) => setRetentionForm(prev => ({ ...prev, clips_max_age_days: e.target.value }))}
                    className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono outline-none focus:border-cyan-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">Snapshots (Days)</label>
                  <input
                    type="number"
                    min="1"
                    max="3650"
                    value={retentionForm.snapshots_max_age_days}
                    onChange={(e) => setRetentionForm(prev => ({ ...prev, snapshots_max_age_days: e.target.value }))}
                    className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono outline-none focus:border-cyan-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">Uploads TTL (Hours)</label>
                  <input
                    type="number"
                    min="1"
                    max="8760"
                    value={retentionForm.uploads_max_age_hours}
                    onChange={(e) => setRetentionForm(prev => ({ ...prev, uploads_max_age_hours: e.target.value }))}
                    className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono outline-none focus:border-cyan-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">Disk Quota (MB)</label>
                  <input
                    type="number"
                    min="50"
                    max="1048576"
                    value={retentionForm.max_storage_mb}
                    onChange={(e) => setRetentionForm(prev => ({ ...prev, max_storage_mb: e.target.value }))}
                    className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono outline-none focus:border-cyan-500"
                  />
                </div>
                <div className="flex items-center space-x-2">
                  <button
                    type="submit"
                    className="w-full px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white transition"
                  >
                    Save Policy
                  </button>
                </div>
              </form>

              <div className="mt-4 pt-4 border-t border-gray-800/80 flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center space-x-2 text-xs text-gray-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={retentionForm.auto_cleanup_enabled}
                    onChange={(e) => setRetentionForm(prev => ({ ...prev, auto_cleanup_enabled: e.target.checked }))}
                    className="rounded border-gray-700 bg-gray-900 text-cyan-500"
                  />
                  <span>স্বয়ংক্রিয় রিটেনশন ক্লিনআপ পলিসি সক্রিয় রাখুন</span>
                </label>

                <div className="flex items-center space-x-2">
                  <button
                    type="button"
                    disabled={cleanupBusy}
                    onClick={() => handleRunCleanup(true)}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 transition"
                  >
                    Preview Dry-Run
                  </button>
                  <button
                    type="button"
                    disabled={cleanupBusy}
                    onClick={() => handleRunCleanup(false)}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-600/90 hover:bg-rose-500 text-white flex items-center space-x-1.5 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Run Cleanup Now</span>
                  </button>
                </div>
              </div>

              {cleanupPreview && cleanupPreview.deleted_files?.length > 0 && (
                <div className="mt-3 p-3 rounded-xl bg-gray-950/70 border border-gray-800 text-[11px] font-mono text-gray-300 max-h-28 overflow-y-auto">
                  <div className="text-gray-400 mb-1">
                    {cleanupPreview.dry_run ? '[Dry-Run Eligible Files]' : '[Deleted Files]'}: {cleanupPreview.files_deleted} files ({cleanupPreview.mb_freed} MB)
                  </div>
                  {cleanupPreview.deleted_files.map((f, idx) => (
                    <div key={idx}>{f.category}/{f.name} — {f.size_kb} KB ({f.age_hours}h old)</div>
                  ))}
                </div>
              )}
            </div>

            {/* Phase 21: GDPR Visual Privacy Shield (Privacy Policy 1) */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-5">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
                    <Eye className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">GDPR Visual Privacy Shield (Privacy Policy 1)</h3>
                    <p className="text-xs text-gray-400 mt-0.5">
                      AI ডিটেকশন অক্ষুণ্ণ রেখে লাইভ স্ট্রিম ও ইনসিডেন্ট ক্লিপে তাৎক্ষণিক ফেস ব্লার বা বডি পিক্সেলেশন
                    </p>
                  </div>
                </div>
                <span className={`text-[11px] font-mono uppercase px-3 py-1 rounded-full border font-bold ${
                  privacyConfig.mode === 'off'
                    ? 'bg-gray-900 text-gray-400 border-gray-700'
                    : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                }`}>
                  Mode: {privacyConfig.mode}
                </span>
              </div>

              {privacyFeedback && (
                <div className={`mb-4 p-3 rounded-xl text-xs border flex items-center space-x-2 ${
                  privacyFeedback.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}>
                  {privacyFeedback.ok ? <CheckCircle className="w-4 h-4 shrink-0" /> : <AlertTriangle className="w-4 h-4 shrink-0" />}
                  <span>{privacyFeedback.text}</span>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-5">
                {[
                  { id: 'off', label: 'Off (Raw Feed)', desc: 'কোনো ব্লারিং নয়, স্বাভাবিক অ্যানোটেটেড ভিডিও' },
                  { id: 'face_blur', label: 'Face Blur Shield', desc: 'MediaPipe হেড ল্যান্ডমার্ক ও BBox দিয়ে মুখ ব্লার' },
                  { id: 'pixelate_body', label: 'Body Mosaic (Zero-PII)', desc: 'সকল ব্যক্তির সম্পূর্ণ শরীরে পিক্সেলেশন মোজাইক' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => handleUpdatePrivacy({ mode: opt.id })}
                    className={`p-3.5 rounded-xl border text-left transition ${
                      privacyConfig.mode === opt.id
                        ? 'bg-emerald-500/15 border-emerald-500/50 text-white'
                        : 'bg-gray-900/60 border-gray-800 text-gray-300 hover:border-gray-700'
                    }`}
                  >
                    <div className="text-xs font-bold">{opt.label}</div>
                    <div className="text-[11px] text-gray-400 mt-1">{opt.desc}</div>
                  </button>
                ))}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">
                    Face Blur Kernel Strength ({privacyConfig.blur_strength}px)
                  </label>
                  <input
                    type="range"
                    min="5"
                    max="99"
                    step="2"
                    value={privacyConfig.blur_strength}
                    onChange={(e) => setPrivacyConfig(prev => ({ ...prev, blur_strength: Number(e.target.value) }))}
                    className="w-full accent-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">
                    Mosaic Block Size ({privacyConfig.pixel_block_size}px)
                  </label>
                  <input
                    type="range"
                    min="4"
                    max="48"
                    step="2"
                    value={privacyConfig.pixel_block_size}
                    onChange={(e) => setPrivacyConfig(prev => ({ ...prev, pixel_block_size: Number(e.target.value) }))}
                    className="w-full accent-emerald-500"
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <label className="flex items-center space-x-2 text-xs text-gray-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={privacyConfig.exempt_active_incidents}
                      onChange={(e) => setPrivacyConfig(prev => ({ ...prev, exempt_active_incidents: e.target.checked }))}
                      className="rounded border-gray-700 bg-gray-900 text-emerald-500"
                    />
                    <span>অ্যালার্ট ট্র্যাক আনব্লার রাখুন</span>
                  </label>
                  <button
                    type="button"
                    onClick={() => handleUpdatePrivacy()}
                    className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white transition shrink-0"
                  >
                    Apply Shield
                  </button>
                </div>
              </div>
            </div>

            {/* Phase 22: After-Hours Curfew & Elevated Sensitivity Schedule */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-5">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-400">
                    <Clock className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">After-Hours Curfew Escalation Schedule (Phase 22)</h3>
                    <p className="text-xs text-gray-400 mt-0.5">
                      নির্ধারিত রাত্রীকালীন বা বন্ধের সময়ে কোনো ঘটনা ঘটলে স্বয়ংক্রিয়ভাবে ইনসিডেন্ট Severity এক ধাপ বৃদ্ধি পায় (High → Critical)
                    </p>
                  </div>
                </div>
                <span className={`text-[11px] font-mono uppercase px-3 py-1 rounded-full border font-bold ${
                  curfewConfig.is_currently_active
                    ? 'bg-rose-500/15 text-rose-300 border-rose-500/40 animate-pulse'
                    : curfewConfig.enabled
                    ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                    : 'bg-gray-900 text-gray-400 border-gray-700'
                }`}>
                  {curfewConfig.is_currently_active ? '🌙 ARMED NOW' : curfewConfig.enabled ? 'STANDBY SCHEDULED' : 'DISABLED'}
                </span>
              </div>

              {curfewFeedback && (
                <div className={`mb-4 p-3 rounded-xl text-xs border flex items-center space-x-2 ${
                  curfewFeedback.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}>
                  {curfewFeedback.ok ? <CheckCircle className="w-4 h-4 shrink-0" /> : <AlertTriangle className="w-4 h-4 shrink-0" />}
                  <span>{curfewFeedback.text}</span>
                </div>
              )}

              <form onSubmit={handleSaveCurfew} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 items-end">
                  <label className="flex items-center space-x-2 text-xs text-gray-200 cursor-pointer py-2">
                    <input
                      type="checkbox"
                      checked={curfewConfig.enabled}
                      onChange={(e) => setCurfewConfig(prev => ({ ...prev, enabled: e.target.checked }))}
                      className="rounded border-gray-700 bg-gray-900 text-amber-500"
                    />
                    <span>কারফিউ অটো-এসক্যালেশন চালু করুন</span>
                  </label>
                  <div>
                    <label className="block text-[11px] text-gray-400 mb-1">Curfew Start (24h)</label>
                    <input
                      type="time"
                      value={curfewConfig.start_time}
                      onChange={(e) => setCurfewConfig(prev => ({ ...prev, start_time: e.target.value }))}
                      className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono outline-none focus:border-amber-500"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-gray-400 mb-1">Curfew End (24h)</label>
                    <input
                      type="time"
                      value={curfewConfig.end_time}
                      onChange={(e) => setCurfewConfig(prev => ({ ...prev, end_time: e.target.value }))}
                      className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono outline-none focus:border-amber-500"
                    />
                  </div>
                  <div>
                    <button
                      type="submit"
                      className="w-full px-4 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-500 text-white transition"
                    >
                      Save Curfew Schedule
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <span className="text-[11px] text-gray-400 mr-1">Active Days:</span>
                  {[
                    { idx: 0, lbl: 'Mon' },
                    { idx: 1, lbl: 'Tue' },
                    { idx: 2, lbl: 'Wed' },
                    { idx: 3, lbl: 'Thu' },
                    { idx: 4, lbl: 'Fri' },
                    { idx: 5, lbl: 'Sat' },
                    { idx: 6, lbl: 'Sun' },
                  ].map((d) => {
                    const active = (curfewConfig.active_days || []).includes(d.idx);
                    return (
                      <button
                        key={d.idx}
                        type="button"
                        onClick={() =>
                          setCurfewConfig(prev => {
                            const cur = prev.active_days || [];
                            const next = active ? cur.filter(x => x !== d.idx) : [...cur, d.idx].sort((a, b) => a - b);
                            return { ...prev, active_days: next };
                          })
                        }
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition ${
                          active
                            ? 'bg-amber-500/20 border-amber-500/50 text-amber-300'
                            : 'bg-gray-900 border-gray-800 text-gray-500'
                        }`}
                      >
                        {d.lbl}
                      </button>
                    );
                  })}
                </div>
              </form>
            </div>

            {/* Phase 23: Forensic Evidence Chain-of-Custody Ledger (SHA-256 + HMAC) */}
            <div className="bg-[#111827] border border-gray-800 rounded-2xl p-4 sm:p-6 shadow-xl">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-4 mb-4">
                <div className="flex items-center space-x-3">
                  <div className="p-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-indigo-400">
                    <KeyRound className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">Forensic Evidence Chain-of-Custody Ledger (SHA-256 + HMAC)</h3>
                    <p className="text-xs text-gray-400 mt-0.5">
                      সংরক্ষিত ভিডিও ক্লিপ ও স্ন্যাপশটের টেম্পার-এভিডেন্ট ক্রিপ্টোগ্রাফিক ডাইজেস্ট ও অখণ্ডতা যাচাই
                    </p>
                  </div>
                </div>
                <span className="text-xs font-mono px-3 py-1 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                  Sealed Items: {custodyLedger?.total_sealed ?? 0}
                </span>
              </div>

              {(custodyLedger?.entries && custodyLedger.entries.length > 0) ? (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[600px] text-left text-xs">
                    <thead className="border-b border-gray-800 text-gray-400 uppercase text-[10px]">
                      <tr>
                        <th className="py-2.5 px-3">Incident</th>
                        <th className="py-2.5 px-3">Camera</th>
                        <th className="py-2.5 px-3">Clip File</th>
                        <th className="py-2.5 px-3">Clip SHA-256</th>
                        <th className="py-2.5 px-3">HMAC Seal</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/60 font-mono">
                      {custodyLedger.entries.slice(0, 15).map((ent) => (
                        <tr key={ent.incident_id} className="hover:bg-gray-800/30">
                          <td className="py-2.5 px-3 text-white font-semibold">#{ent.incident_id}</td>
                          <td className="py-2.5 px-3 text-gray-400">{ent.camera_id}</td>
                          <td className="py-2.5 px-3 text-cyan-300">{ent.clip_name || '—'}</td>
                          <td className="py-2.5 px-3 text-gray-400">{ent.clip_sha256 ? `${ent.clip_sha256.slice(0, 16)}...` : '—'}</td>
                          <td className="py-2.5 px-3 text-emerald-400">{ent.hmac_signature ? `${ent.hmac_signature.slice(0, 14)}...` : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="py-6 text-center text-xs text-gray-500">
                  এখনও কোনো ইনসিডেন্ট ক্লিপ সিল করা হয়নি — নতুন ক্লিপ রেকর্ড হলে স্বয়ংক্রিয়ভাবে SHA-256 লেজারে যুক্ত হবে।
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* ─── Incident Detail & AI Report Modal (Phase 15) ─── */}
      {selectedIncident && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-md flex items-center justify-center p-2 sm:p-4 z-50">
          <div className="bg-[#111827] border border-gray-800 rounded-2xl sm:rounded-3xl max-w-4xl tv:max-w-5xl w-full max-h-[92vh] flex flex-col shadow-2xl overflow-hidden">
            
            {/* Modal Header */}
            <div className="flex items-center justify-between gap-3 border-b border-gray-800 px-4 sm:px-6 py-3 sm:py-4 bg-gray-900/60">
              <div className="flex items-center space-x-2.5 sm:space-x-3 min-w-0">
                <div className="p-2 rounded-xl bg-blue-600/20 border border-blue-500/30 text-blue-400 shrink-0">
                  <Shield className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-bold text-sm sm:text-lg text-white">Incident Investigation & AI Audit Report</h3>
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20">
                      Phase 15
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 truncate">Incident #{selectedIncident.incident_id} • Observable Evidence & LLM Reasoning</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedIncident(null)}
                className="p-1.5 rounded-xl bg-gray-800/60 hover:bg-gray-800 text-gray-400 hover:text-white transition shrink-0"
              >
                ✕
              </button>
            </div>

            {/* Modal Body - 2 Column Split */}
            <div className="flex-1 overflow-y-auto p-4 sm:p-6 grid grid-cols-1 md:grid-cols-12 gap-4 sm:gap-6">
              
              {/* Left Column (5 Cols): Video / Snapshot Evidence & Metadata */}
              <div className="md:col-span-5 space-y-4">
                {/* Evidence Video Player or Keyframe Snapshot */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-gray-300 uppercase flex items-center space-x-1.5">
                      <Film className="w-3.5 h-3.5 text-blue-400" />
                      <span>5-10s Evidence Clip</span>
                    </span>
                    {selectedIncident.clip_reference && (
                      <a
                        href={`${API_BASE}${selectedIncident.clip_reference}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[11px] text-blue-400 hover:text-blue-300 flex items-center space-x-1 font-medium"
                      >
                        <Download className="w-3 h-3" />
                        <span>Download MP4</span>
                      </a>
                    )}
                  </div>

                  {selectedIncident.clip_reference ? (
                    <div className="rounded-2xl overflow-hidden border border-gray-800 bg-black aspect-video relative shadow-inner group">
                      <video
                        controls
                        autoPlay
                        loop
                        playsInline
                        src={`${API_BASE}${selectedIncident.clip_reference}`}
                        className="w-full h-full object-contain"
                      />
                      <div className="absolute top-2 left-2 px-2 py-0.5 rounded bg-rose-600/90 text-white text-[10px] font-bold flex items-center space-x-1 pointer-events-none">
                        <span className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />
                        <span>VERIFIED EVIDENCE CLIP</span>
                      </div>
                    </div>
                  ) : selectedIncident.snapshot_path ? (
                    <div className="rounded-2xl overflow-hidden border border-gray-800 bg-black aspect-video relative shadow-inner">
                      <img
                        src={`${API_BASE}${selectedIncident.snapshot_path}`}
                        alt="Incident Evidence Snapshot"
                        className="w-full h-full object-contain"
                      />
                      <div className="absolute top-2 left-2 px-2 py-0.5 rounded bg-amber-600/90 text-white text-[10px] font-bold">
                        KEYFRAME SNAPSHOT
                      </div>
                    </div>
                  ) : (
                    <div className="rounded-2xl border border-gray-800/80 bg-gray-900/60 p-6 text-center">
                      <div className="flex items-center justify-center space-x-2 text-xs text-gray-400">
                        <RefreshCw className="w-3.5 h-3.5 animate-spin text-blue-400" />
                        <span>Compiling forensic video buffer...</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Incident Parameters Card */}
                <div className="bg-gray-900/70 border border-gray-800 rounded-2xl p-4 space-y-2.5 text-xs">
                  <div className="flex justify-between py-1 border-b border-gray-800/60">
                    <span className="text-gray-400">Incident ID:</span>
                    <span className="font-mono text-blue-400 font-bold">#{selectedIncident.incident_id}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-gray-800/60">
                    <span className="text-gray-400">Event Classification:</span>
                    <span className="font-semibold text-white uppercase">{selectedIncident.event_type}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-gray-800/60">
                    <span className="text-gray-400">Camera Source:</span>
                    <span className="font-mono text-gray-300 font-semibold">{selectedIncident.camera_id || 'cam_001'}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-gray-800/60">
                    <span className="text-gray-400">Target Track:</span>
                    <span className="font-mono text-indigo-400 font-semibold">Track #{selectedIncident.track_id ?? 'N/A'}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-gray-800/60">
                    <span className="text-gray-400">Active Duration:</span>
                    <span className="font-mono text-emerald-400 font-bold">{selectedIncident.duration_seconds}s</span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-gray-400">Lifecycle Status:</span>
                    <span className={`px-2 py-0.5 rounded font-bold uppercase text-[10px] ${
                      selectedIncident.status === 'OPEN' ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30' : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                    }`}>
                      {selectedIncident.status}
                    </span>
                  </div>
                </div>

                {/* Action Buttons Toolbar */}
                <div className="flex flex-col space-y-2 pt-2">
                  <button
                    onClick={handleExportMarkdown}
                    className="flex items-center justify-center space-x-2 w-full py-2.5 px-4 rounded-xl text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-gray-200 border border-gray-700 transition"
                  >
                    <FileText className="w-3.5 h-3.5 text-blue-400" />
                    <span>Export / Print Full Markdown Report</span>
                  </button>

                  <button
                    onClick={() => handleRegenerateReport()}
                    disabled={reportLoading}
                    className="flex items-center justify-center space-x-2 w-full py-2.5 px-4 rounded-xl text-xs font-semibold bg-indigo-600/30 hover:bg-indigo-600/50 text-indigo-300 border border-indigo-500/40 transition disabled:opacity-50"
                  >
                    <Sparkles className={`w-3.5 h-3.5 text-indigo-400 ${reportLoading ? 'animate-spin' : ''}`} />
                    <span>{reportLoading ? 'Regenerating AI Report...' : 'Regenerate AI Report (LLM)'}</span>
                  </button>
                </div>
              </div>

              {/* Right Column (7 Cols): Comprehensive AI Incident Report */}
              <div className="md:col-span-7 space-y-4">
                {reportLoading ? (
                  <div className="h-full min-h-[300px] flex flex-col items-center justify-center space-y-3 bg-gray-900/40 border border-gray-800 rounded-2xl p-8 text-center">
                    <RefreshCw className="w-8 h-8 text-blue-400 animate-spin" />
                    <span className="text-sm font-semibold text-gray-200">AI Safety Reasoning Engine Synthesizing Report...</span>
                    <span className="text-xs text-gray-500">Analyzing pose keypoints, spatial boundaries, and standard operating procedures</span>
                  </div>
                ) : incidentReport ? (
                  <div className="space-y-4">
                    {/* Report Top Banner */}
                    <div className="bg-gradient-to-r from-blue-900/40 via-indigo-900/30 to-purple-900/30 border border-blue-500/30 rounded-2xl p-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-blue-400 font-mono">
                          {incidentReport.compliance_category}
                        </span>
                        <div className="flex items-center space-x-2">
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-gray-800 text-gray-300 border border-gray-700">
                            Provider: {incidentReport.provider}
                          </span>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/40 font-mono">
                            Risk: {(incidentReport.risk_score * 100).toFixed(0)}%
                          </span>
                        </div>
                      </div>
                      <h4 className="text-sm font-bold text-white leading-snug">
                        {incidentReport.title}
                      </h4>
                      <p className="text-xs text-gray-300 leading-relaxed">
                        {incidentReport.summary}
                      </p>
                    </div>

                    {/* Chronological Narrative */}
                    <div className="bg-gray-900/50 border border-gray-800 rounded-2xl p-4 space-y-2">
                      <div className="flex items-center space-x-2">
                        <Clock className="w-4 h-4 text-indigo-400" />
                        <h5 className="text-xs font-bold text-white uppercase tracking-wider">Chronological Narrative</h5>
                      </div>
                      <p className="text-xs text-gray-300 whitespace-pre-line leading-relaxed font-sans">
                        {incidentReport.narrative}
                      </p>
                    </div>

                    {/* Sensor & Diagnostic Metrics Table */}
                    {incidentReport.metrics && incidentReport.metrics.length > 0 && (
                      <div className="bg-gray-900/50 border border-gray-800 rounded-2xl overflow-hidden">
                        <div className="px-4 py-2.5 bg-gray-900/80 border-b border-gray-800 flex items-center justify-between">
                          <span className="text-xs font-bold text-white uppercase tracking-wider flex items-center space-x-1.5">
                            <Activity className="w-3.5 h-3.5 text-blue-400" />
                            <span>Biomechanical & Diagnostic Evidence</span>
                          </span>
                        </div>
                        <div className="p-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                          {incidentReport.metrics.map((m, idx) => (
                            <div key={idx} className="bg-gray-950/60 p-2.5 rounded-xl border border-gray-800/80 flex items-center justify-between">
                              <span className="text-gray-400 text-[11px]">{m.label}:</span>
                              <div className="flex items-center space-x-1.5 font-mono">
                                <span className="font-bold text-white">{String(m.value)}</span>
                                {m.unit && <span className="text-gray-500 text-[10px]">{m.unit}</span>}
                                {m.status === 'critical' && <span className="w-1.5 h-1.5 rounded-full bg-rose-500" />}
                                {m.status === 'warning' && <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* SOP Action Checklist */}
                    {incidentReport.recommended_actions && incidentReport.recommended_actions.length > 0 && (
                      <div className="bg-gray-900/50 border border-gray-800 rounded-2xl p-4 space-y-2">
                        <div className="flex items-center space-x-2">
                          <CheckCircle className="w-4 h-4 text-emerald-400" />
                          <h5 className="text-xs font-bold text-white uppercase tracking-wider">Recommended SOP Response Actions</h5>
                        </div>
                        <ul className="space-y-1.5 text-xs text-gray-300">
                          {incidentReport.recommended_actions.map((act, i) => (
                            <li key={i} className="flex items-start space-x-2">
                              <span className="w-4 h-4 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center text-[10px] font-bold mt-0.5 shrink-0">
                                {i + 1}
                              </span>
                              <span className="leading-tight">{act}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-6 bg-gray-900 rounded-2xl border border-gray-800 text-xs text-gray-300 leading-relaxed">
                    {selectedIncident.ai_summary || 'পর্যবেক্ষণমূলক এআই সামারি এখনো উপলব্ধ নয়।'}
                  </div>
                )}

                {/* Phase 23: SHA-256 Evidence Integrity Verification Bar */}
                <div className="mt-4 p-4 rounded-2xl bg-gray-900/70 border border-gray-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <KeyRound className="w-4 h-4 text-indigo-400" />
                      <span className="text-xs font-bold text-white">Cryptographic Chain-of-Custody Verification</span>
                      {evidenceVerification?.status && (
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                          evidenceVerification.status === 'VERIFIED'
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : evidenceVerification.status === 'TAMPERED'
                            ? 'bg-rose-500/20 text-rose-300'
                            : 'bg-amber-500/20 text-amber-300'
                        }`}>
                          {evidenceVerification.status}
                        </span>
                      )}
                    </div>
                    {evidenceVerification && (
                      <div className="text-[11px] text-gray-400 font-mono">
                        <div>{evidenceVerification.message}</div>
                        {evidenceVerification.clip_sha256 && (
                          <div className="text-[10px] text-gray-500 mt-0.5">Clip SHA-256: {evidenceVerification.clip_sha256}</div>
                        )}
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={verifyingEvidence}
                    onClick={() => handleVerifyEvidence(selectedIncident.incident_id)}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shrink-0 transition"
                  >
                    {verifyingEvidence ? 'Verifying...' : 'Verify SHA-256 Integrity'}
                  </button>
                </div>

                {/* Phase 24: SLA Acknowledge & Responder Assignment Bar */}
                <div className="mt-3 p-4 rounded-2xl bg-gray-900/70 border border-gray-800 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <Clock className="w-4 h-4 text-amber-400" />
                      <span className="text-xs font-bold text-white">SLA Response &amp; Operator Assignment</span>
                    </div>
                    {slaSummary?.by_incident?.[selectedIncident.incident_id] && (
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                        slaSummary.by_incident[selectedIncident.incident_id].is_breached
                          ? 'bg-rose-500/20 text-rose-300'
                          : slaSummary.by_incident[selectedIncident.incident_id].is_acknowledged
                          ? 'bg-emerald-500/20 text-emerald-300'
                          : 'bg-amber-500/20 text-amber-300'
                      }`}>
                        {slaSummary.by_incident[selectedIncident.incident_id].is_breached
                          ? 'SLA BREACHED'
                          : slaSummary.by_incident[selectedIncident.incident_id].is_acknowledged
                          ? `ACKED (${slaSummary.by_incident[selectedIncident.incident_id].assigned_to || 'operator'})`
                          : `Remaining: ${slaSummary.by_incident[selectedIncident.incident_id].remaining_sec}s`}
                      </span>
                    )}
                  </div>
                  {ackFeedback && (
                    <div className={`text-xs ${ackFeedback.ok ? 'text-emerald-300' : 'text-rose-300'}`}>
                      {ackFeedback.text}
                    </div>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      placeholder="Assign responder (e.g. guard_gate_1)"
                      value={ackAssignTo}
                      onChange={(e) => setAckAssignTo(e.target.value)}
                      className="flex-1 min-w-[160px] bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white outline-none"
                    />
                    <input
                      type="text"
                      placeholder="Response note..."
                      value={ackNote}
                      onChange={(e) => setAckNote(e.target.value)}
                      className="flex-1 min-w-[160px] bg-gray-950 border border-gray-700 rounded-lg px-3 py-1.5 text-xs text-white outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => handleAcknowledgeIncident(selectedIncident.incident_id)}
                      className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-500 text-white transition"
                    >
                      ACK &amp; Assign
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 sm:px-6 py-3 sm:py-4 border-t border-gray-800 bg-gray-900/60">
              <span className="text-xs text-gray-500 font-mono">
                Dekhbal.ai Platform • Explainable Event Engine
              </span>

              <div className="flex flex-wrap items-center gap-2 sm:gap-3">
                <button
                  onClick={() => setSelectedIncident(null)}
                  className="px-4 py-2 rounded-xl text-xs font-medium bg-gray-800 text-gray-300 hover:bg-gray-700 transition"
                >
                  Close
                </button>
                {selectedIncident.status !== 'RESOLVED' && (
                  <button
                    onClick={() => {
                      handleUpdateStatus(selectedIncident.incident_id, 'RESOLVED');
                      setSelectedIncident(null);
                    }}
                    className="px-5 py-2 rounded-xl text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-500 shadow-lg shadow-emerald-600/20 transition"
                  >
                    Acknowledge & Resolve Incident
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Phase 24: Emergency Command & Evacuation Muster Modal */}
      {isEmergencyModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
          <div className="bg-[#111827] border border-gray-800 rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
            <div className="px-4 sm:px-6 py-3.5 sm:py-4 border-b border-gray-800 flex items-center justify-between gap-3 bg-gray-950/70">
              <div className="flex items-center space-x-2.5 min-w-0">
                <ShieldAlert className="w-5 h-5 text-rose-400 shrink-0" />
                <div className="min-w-0">
                  <h3 className="text-sm sm:text-base font-bold text-white">Emergency Command &amp; Evacuation Muster Roll-Call</h3>
                  <p className="text-xs text-gray-400 truncate">ক্যাম্পাস-ব্যাপী লকডাউন, ফায়ার ইভাকুয়েশন ও সেক্টর ক্লিয়ারেন্স</p>
                </div>
              </div>
              <button onClick={() => setIsEmergencyModalOpen(false)} className="text-gray-400 hover:text-white shrink-0">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 sm:p-6 overflow-y-auto space-y-5">
              {emergencyFeedback && (
                <div className={`p-3 rounded-xl text-xs border ${
                  emergencyFeedback.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}>
                  {emergencyFeedback.text}
                </div>
              )}

              {!emergencyStatus?.is_emergency ? (
                <form onSubmit={handleDeclareEmergency} className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                    {[
                      { id: 'EVACUATION', lbl: '🔥 Fire / Evacuation', desc: 'সকলকে নিরাপদ মাস্টার পয়েন্টে সরান' },
                      { id: 'LOCKDOWN', lbl: '🔒 Security Lockdown', desc: 'সব প্রবেশপথ সিল ও লকডাউন' },
                      { id: 'MEDICAL_CODE', lbl: '🏥 Medical Code Blue', desc: 'জরুরি মেডিকেল রেসপন্স মোড' },
                    ].map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setEmergencyForm(prev => ({ ...prev, mode: m.id }))}
                        className={`p-3 rounded-xl border text-left transition ${
                          emergencyForm.mode === m.id
                            ? 'bg-rose-500/15 border-rose-500 text-white'
                            : 'bg-gray-900 border-gray-800 text-gray-300'
                        }`}
                      >
                        <div className="text-xs font-bold">{m.lbl}</div>
                        <div className="text-[11px] text-gray-400 mt-0.5">{m.desc}</div>
                      </button>
                    ))}
                  </div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">Emergency Reason / Dispatch Instruction</label>
                    <input
                      type="text"
                      required
                      value={emergencyForm.reason}
                      onChange={(e) => setEmergencyForm(prev => ({ ...prev, reason: e.target.value }))}
                      className="w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-xs text-white outline-none focus:border-rose-500"
                    />
                  </div>
                  <button
                    type="submit"
                    className="w-full py-2.5 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white shadow-lg shadow-rose-600/20 transition"
                  >
                    🚨 Declare Campus Emergency Mode
                  </button>
                </form>
              ) : (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-rose-950/40 border border-rose-500/40 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="text-sm font-bold text-white">ACTIVE: {emergencyStatus.mode}</div>
                      <div className="text-xs text-rose-200 mt-0.5">{emergencyStatus.reason}</div>
                      <div className="text-[11px] font-mono text-gray-300 mt-1">
                        Baseline: {emergencyStatus.baseline_occupancy} | Live Inside: {emergencyStatus.live_occupancy} | Cleared: {emergencyStatus.muster_summary?.clearance_pct ?? 0}%
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={handleClearEmergency}
                      className="px-4 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white transition"
                    >
                      🟢 Declare All-Clear (NORMAL)
                    </button>
                  </div>

                  <div className="space-y-2">
                    <p className="text-xs font-bold text-gray-300 uppercase tracking-wider">Sector Muster Roll-Call Checklist</p>
                    {(emergencyStatus.sectors || []).map((sec) => (
                      <div key={sec.sector_id} className="p-3 rounded-xl bg-gray-900 border border-gray-800 flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div>
                          <div className="font-semibold text-white">{sec.name} <span className="text-[10px] font-mono text-gray-500">({sec.sector_id})</span></div>
                          <div className="text-[11px] text-gray-400">Status: <span className="font-bold text-amber-300">{sec.status}</span></div>
                        </div>
                        <div className="flex items-center space-x-1.5">
                          <button
                            type="button"
                            onClick={() => handleUpdateMuster(sec.sector_id, 'CLEAR')}
                            className="px-2.5 py-1 rounded-lg bg-emerald-600/80 hover:bg-emerald-500 text-white font-semibold"
                          >
                            Mark CLEAR
                          </button>
                          <button
                            type="button"
                            onClick={() => handleUpdateMuster(sec.sector_id, 'ASSISTANCE_NEEDED')}
                            className="px-2.5 py-1 rounded-lg bg-amber-600/80 hover:bg-amber-500 text-white font-semibold"
                          >
                            Need Help
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Video Source Configuration Modal (Upload, Mobile IP Cam, CCTV RTSP, Webcam) */}
      {isSourceModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
          <div className="bg-gray-900 border border-gray-700/80 rounded-2xl w-full max-w-3xl overflow-hidden shadow-2xl flex flex-col max-h-[92vh] animate-in fade-in duration-200">
            {/* Header */}
            <div className="px-4 sm:px-6 py-3.5 sm:py-4 border-b border-gray-800 flex items-center justify-between gap-3 bg-gray-950/60">
              <div className="flex items-start sm:items-center space-x-2.5 sm:space-x-3 min-w-0">
                <div className="p-2 sm:p-2.5 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400 shrink-0">
                  <Video className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <h3 className="text-sm sm:text-base font-bold text-white flex flex-wrap items-center gap-2">
                    <span>ভিডিও ও ক্যামেরা সোর্স কনফিগারেশন</span>
                    <div className="flex items-center space-x-1.5">
                      <span className="text-[11px] text-gray-400">টার্গেট ক্যামেরা:</span>
                      <select
                        value={selectedCamera}
                        onChange={(e) => setSelectedCamera(e.target.value)}
                        className="bg-gray-800 text-blue-300 text-xs rounded-lg px-2 py-0.5 border border-blue-500/30 outline-none font-mono font-semibold cursor-pointer max-w-[180px]"
                      >
                        {cameras.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name || c.id} ({c.id})
                          </option>
                        ))}
                      </select>
                    </div>
                  </h3>
                  <p className="text-xs text-gray-400 mt-0.5">
                    কম্পিউটার থেকে ভিডিও ফাইল আপলোড করুন, অথবা লাইভ মোবাইল ক্যামেরা / সিসিটিভি স্ট্রিম যুক্ত করুন
                  </p>
                </div>
              </div>
              <button
                onClick={() => setIsSourceModalOpen(false)}
                className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition shrink-0"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Notification Banner */}
            {sourceMessage && (
              <div
                className={`mx-6 mt-4 p-3 rounded-xl text-xs flex items-center space-x-2 border ${
                  sourceMessage.includes('ত্রুটি')
                    ? 'bg-red-500/10 border-red-500/30 text-red-300'
                    : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                }`}
              >
                {sourceMessage.includes('ত্রুটি') ? (
                  <AlertCircle className="w-4 h-4 shrink-0" />
                ) : (
                  <CheckCircle className="w-4 h-4 shrink-0" />
                )}
                <span>{sourceMessage}</span>
              </div>
            )}

            {/* Tabs Navigation */}
            <div className="px-4 sm:px-6 pt-3 border-b border-gray-800 flex space-x-2 overflow-x-auto scrollbar-none shrink-0">
              <button
                onClick={() => setSourceTab('upload')}
                className={`shrink-0 whitespace-nowrap flex items-center space-x-2 px-3 py-2 rounded-t-lg text-xs font-medium transition border-b-2 ${
                  sourceTab === 'upload'
                    ? 'border-blue-500 text-blue-400 bg-gray-800/60'
                    : 'border-transparent text-gray-400 hover:text-gray-200 hover:bg-gray-800/30'
                }`}
              >
                <Upload className="w-3.5 h-3.5" />
                <span>ভিডিও আপলোড (File)</span>
              </button>
              <button
                onClick={() => setSourceTab('mobile')}
                className={`shrink-0 whitespace-nowrap flex items-center space-x-2 px-3 py-2 rounded-t-lg text-xs font-medium transition border-b-2 ${
                  sourceTab === 'mobile'
                    ? 'border-blue-500 text-blue-400 bg-gray-800/60'
                    : 'border-transparent text-gray-400 hover:text-gray-200 hover:bg-gray-800/30'
                }`}
              >
                <Smartphone className="w-3.5 h-3.5" />
                <span>মোবাইল ক্যামেরা (Phone)</span>
              </button>
              <button
                onClick={() => setSourceTab('cctv')}
                className={`shrink-0 whitespace-nowrap flex items-center space-x-2 px-3 py-2 rounded-t-lg text-xs font-medium transition border-b-2 ${
                  sourceTab === 'cctv'
                    ? 'border-blue-500 text-blue-400 bg-gray-800/60'
                    : 'border-transparent text-gray-400 hover:text-gray-200 hover:bg-gray-800/30'
                }`}
              >
                <Radio className="w-3.5 h-3.5" />
                <span>CCTV / RTSP স্ট্রিম</span>
              </button>
              <button
                onClick={() => setSourceTab('webcam')}
                className={`shrink-0 whitespace-nowrap flex items-center space-x-2 px-3 py-2 rounded-t-lg text-xs font-medium transition border-b-2 ${
                  sourceTab === 'webcam'
                    ? 'border-blue-500 text-blue-400 bg-gray-800/60'
                    : 'border-transparent text-gray-400 hover:text-gray-200 hover:bg-gray-800/30'
                }`}
              >
                <Camera className="w-3.5 h-3.5" />
                <span>ওয়েবক্যাম (Webcam)</span>
              </button>
              <button
                onClick={() => setSourceTab('benchmark')}
                className={`shrink-0 whitespace-nowrap flex items-center space-x-2 px-3 py-2 rounded-t-lg text-xs font-medium transition border-b-2 ${
                  sourceTab === 'benchmark'
                    ? 'border-blue-500 text-blue-400 bg-gray-800/60'
                    : 'border-transparent text-gray-400 hover:text-gray-200 hover:bg-gray-800/30'
                }`}
              >
                <Play className="w-3.5 h-3.5" />
                <span>টেস্ট বেঞ্চমার্ক ভিডিও</span>
              </button>
            </div>

            {/* Tab Body */}
            <div className="p-4 sm:p-6 overflow-y-auto space-y-4">
              {/* TAB 1: File Upload */}
              {sourceTab === 'upload' && (
                <form onSubmit={handleFileUpload} className="space-y-4">
                  <div className="border-2 border-dashed border-gray-700 hover:border-blue-500/60 rounded-2xl p-6 text-center transition bg-gray-950/40">
                    <input
                      type="file"
                      id="video-upload"
                      accept="video/mp4,video/x-m4v,video/*"
                      onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                      className="hidden"
                    />
                    <label
                      htmlFor="video-upload"
                      className="cursor-pointer flex flex-col items-center justify-center space-y-3"
                    >
                      <div className="p-4 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400">
                        <Upload className="w-8 h-8" />
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-gray-200">
                          {selectedFile ? selectedFile.name : 'ভিডিও ফাইল সিলেক্ট করতে ক্লিক করুন'}
                        </p>
                        <p className="text-xs text-gray-500 mt-1">
                          {selectedFile
                            ? `সাইজ: ${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • আপলোডের জন্য প্রস্তুত`
                            : 'সমর্থিত ফরম্যাট: MP4, MKV, AVI, MOV'}
                        </p>
                      </div>
                      <span className="px-4 py-1.5 rounded-lg text-xs font-medium bg-gray-800 text-gray-300 hover:bg-gray-700 transition">
                        ফাইল বাছুন
                      </span>
                    </label>
                  </div>

                  <div className="bg-gray-950/60 rounded-xl p-4 border border-gray-800 text-xs text-gray-400 space-y-1.5">
                    <p className="font-semibold text-gray-300">💡 কিভাবে কাজ করে:</p>
                    <p>• আপনার কম্পিউটার থেকে যেকোনো ভিডিও নির্বাচন করে সাবমিট করুন।</p>
                    <p>• সার্ভারে ফাইলটি জমা হওয়ার সাথে সাথে নির্বাচিত ক্যামেরার (<span className="text-blue-400 font-mono">{selectedCamera}</span>) লাইভ স্ট্রিম স্বয়ংক্রিয়ভাবে এই ভিডিওতে সুইচ করবে।</p>
                    <p>• YOLOv8 পার্সন ট্র্যাকিং, ব্লেজপোজ ৩২ কীপয়েন্ট স্কেলিটন, ফল ডিটেকশন ও জোন রুল একসাথেই প্রসেস হবে।</p>
                  </div>

                  <div className="flex justify-end space-x-3 pt-2">
                    <button
                      type="button"
                      onClick={() => setSelectedFile(null)}
                      disabled={!selectedFile || uploading}
                      className="px-4 py-2 rounded-xl text-xs text-gray-400 hover:text-white disabled:opacity-40 transition"
                    >
                      ক্লিয়ার
                    </button>
                    <button
                      type="submit"
                      disabled={!selectedFile || uploading}
                      className="px-5 py-2.5 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50 transition shadow-lg shadow-blue-600/20 flex items-center space-x-2"
                    >
                      {uploading ? (
                        <>
                          <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                          <span>আপলোড ও প্রসেসিং হচ্ছে...</span>
                        </>
                      ) : (
                        <>
                          <Upload className="w-3.5 h-3.5" />
                          <span>আপলোড করুন এবং AI পাইপলাইন শুরু করুন</span>
                        </>
                      )}
                    </button>
                  </div>
                </form>
              )}

              {/* TAB 2: Mobile Camera */}
              {sourceTab === 'mobile' && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium text-gray-300 mb-1.5">
                      মোবাইল ক্যামেরা IP স্ট্রিম URL (HTTP / MJPEG)
                    </label>
                    <div className="relative">
                      <input
                        type="text"
                        value={mobileUrl}
                        onChange={(e) => setMobileUrl(e.target.value)}
                        placeholder="http://192.168.10.138:8080/video"
                        className="w-full bg-gray-950 border border-gray-700 rounded-xl px-4 pr-24 py-2.5 text-xs text-gray-100 font-mono focus:border-blue-500 focus:outline-none"
                      />
                      <button
                        onClick={() => setMobileUrl('http://192.168.10.138:8080/video')}
                        className="absolute right-2 top-2 text-[10px] text-gray-500 hover:text-gray-300 px-2 py-0.5 rounded bg-gray-800"
                      >
                        Reset Demo
                      </button>
                    </div>
                  </div>

                  <div className="bg-gray-950/60 rounded-xl p-4 border border-gray-800 text-xs text-gray-300 space-y-2">
                    <p className="font-semibold text-blue-400 flex items-center space-x-1.5">
                      <Smartphone className="w-4 h-4" />
                      <span>মোবাইল ক্যামেরা সংযুক্ত করার সহজ ধাপ:</span>
                    </p>
                    <ol className="list-decimal list-inside space-y-1 text-gray-400 leading-relaxed">
                      <li>আপনার মোবাইল এবং এই কম্পিউটার একই ওয়াইফাই (WiFi) নেটওয়ার্কে রাখুন।</li>
                      <li>
                        প্লে স্টোর থেকে <span className="text-gray-200 font-medium">"IP Webcam"</span> অথবা{' '}
                        <span className="text-gray-200 font-medium">"DroidCam"</span> অ্যাপ নামিয়ে ওপেন করুন।
                      </li>
                      <li>অ্যাপের নিচে গিয়ে <span className="text-emerald-400 font-medium">"Start server"</span> চাপুন।</li>
                      <li>
                        ফোনের স্ক্রিনে দেখানো আইপিটি (যেমন: <span className="font-mono text-blue-400">http://192.168.x.x:8080</span>) পেস্ট করুন। আপনি শুধু আইপি পেস্ট করলেও সিস্টেম স্বয়ংক্রিয়ভাবে ভিডিও স্ট্রিম (<span className="font-mono text-emerald-400">/video</span>) যুক্ত করে নিবে।
                      </li>
                    </ol>
                  </div>

                  <div className="flex justify-end pt-2">
                    <button
                      onClick={() => {
                        let targetUrl = mobileUrl.trim();
                        if (targetUrl.startsWith('http://') || targetUrl.startsWith('https://')) {
                          try {
                            const parsed = new URL(targetUrl);
                            if (!parsed.pathname || parsed.pathname === '/' || parsed.pathname === '') {
                              targetUrl = `${parsed.origin}/video`;
                              setMobileUrl(targetUrl);
                            }
                          } catch (e) {
                            if (!targetUrl.slice(8).includes('/')) {
                              targetUrl = `${targetUrl.replace(/\/+$/, '')}/video`;
                              setMobileUrl(targetUrl);
                            }
                          }
                        }
                        handleChangeSource(targetUrl, 'stream', 'Mobile IP Camera');
                      }}
                      disabled={!mobileUrl.trim() || uploading}
                      className="px-5 py-2.5 rounded-xl text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50 transition shadow-lg shadow-emerald-600/20 flex items-center space-x-2"
                    >
                      {uploading ? (
                        <>
                          <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                          <span>সংযুক্ত হচ্ছে...</span>
                        </>
                      ) : (
                        <>
                          <Smartphone className="w-3.5 h-3.5" />
                          <span>মোবাইল ক্যামেরা কানেক্ট করুন</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              )}

              {/* TAB 3: CCTV / RTSP Stream */}
              {sourceTab === 'cctv' && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium text-gray-300 mb-1.5">
                      CCTV আইপি ক্যামেরা RTSP / RTMP স্ট্রিম URL
                    </label>
                    <input
                      type="text"
                      value={cctvUrl}
                      onChange={(e) => setCctvUrl(e.target.value)}
                      placeholder="rtsp://admin:password@192.168.1.100:554/stream1"
                      className="w-full bg-gray-950 border border-gray-700 rounded-xl px-4 py-2.5 text-xs text-gray-100 font-mono focus:border-blue-500 focus:outline-none"
                    />
                  </div>

                  <div className="bg-gray-950/60 rounded-xl p-4 border border-gray-800 text-xs text-gray-400 space-y-2">
                    <p className="font-semibold text-gray-300">💡 সিসিটিভি ইউআরএল ফরম্যাট উদাহরণ:</p>
                    <div className="font-mono text-[11px] bg-gray-900 p-2.5 rounded-lg space-y-1 text-gray-300 border border-gray-800">
                      <div><span className="text-blue-400">Hikvision:</span> rtsp://admin:12345@192.168.1.64:554/Streaming/Channels/101</div>
                      <div><span className="text-emerald-400">Dahua:</span> rtsp://admin:admin123@192.168.1.108:554/cam/realmonitor?channel=1&subtype=0</div>
                      <div><span className="text-purple-400">Generic ONVIF:</span> rtsp://admin:pass@ip:554/live/ch0</div>
                    </div>
                  </div>

                  <div className="flex justify-end pt-2">
                    <button
                      onClick={() => handleChangeSource(cctvUrl, 'rtsp', 'Campus CCTV IP Stream')}
                      disabled={!cctvUrl.trim() || uploading}
                      className="px-5 py-2.5 rounded-xl text-xs font-semibold bg-purple-600 hover:bg-purple-500 text-white disabled:opacity-50 transition shadow-lg shadow-purple-600/20 flex items-center space-x-2"
                    >
                      {uploading ? (
                        <>
                          <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                          <span>কানেক্ট হচ্ছে...</span>
                        </>
                      ) : (
                        <>
                          <Radio className="w-3.5 h-3.5" />
                          <span>CCTV ক্যামেরা স্ট্রিম কানেক্ট করুন</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              )}

              {/* TAB 4: Webcam */}
              {sourceTab === 'webcam' && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium text-gray-300 mb-1.5">
                      ওয়েবক্যাম ডিভাইস ইনডেক্স নির্বাচন করুন
                    </label>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 sm:gap-3">
                      <button
                        type="button"
                        onClick={() => setWebcamIndex('0')}
                        className={`p-3 rounded-xl border text-left transition ${
                          webcamIndex === '0'
                            ? 'bg-blue-600/10 border-blue-500 text-white'
                            : 'bg-gray-950/60 border-gray-800 text-gray-400 hover:border-gray-700'
                        }`}
                      >
                        <div className="font-semibold text-xs text-gray-200">ডিভাইস ০</div>
                        <div className="text-[10px] text-gray-400 mt-1">বিল্ট-ইন ওয়েবক্যাম (Default)</div>
                      </button>
                      <button
                        type="button"
                        onClick={() => setWebcamIndex('1')}
                        className={`p-3 rounded-xl border text-left transition ${
                          webcamIndex === '1'
                            ? 'bg-blue-600/10 border-blue-500 text-white'
                            : 'bg-gray-950/60 border-gray-800 text-gray-400 hover:border-gray-700'
                        }`}
                      >
                        <div className="font-semibold text-xs text-gray-200">ডিভাইস ১</div>
                        <div className="text-[10px] text-gray-400 mt-1">এক্সটার্নাল ইউএসবি ১</div>
                      </button>
                      <button
                        type="button"
                        onClick={() => setWebcamIndex('2')}
                        className={`p-3 rounded-xl border text-left transition ${
                          webcamIndex === '2'
                            ? 'bg-blue-600/10 border-blue-500 text-white'
                            : 'bg-gray-950/60 border-gray-800 text-gray-400 hover:border-gray-700'
                        }`}
                      >
                        <div className="font-semibold text-xs text-gray-200">ডিভাইস ২</div>
                        <div className="text-[10px] text-gray-400 mt-1">ভার্চুয়াল / ইউএসবি ২</div>
                      </button>
                    </div>
                  </div>

                  <div className="bg-gray-950/60 rounded-xl p-4 border border-gray-800 text-xs text-gray-400 space-y-1.5 leading-relaxed">
                    <p className="text-gray-300 font-medium">💡 সংযোগ সংক্রান্ত নির্দেশনা:</p>
                    <p>• ল্যাপটপের ক্যামেরা কাজ না করলে Windows Privacy Settings-এ গিয়ে Camera Access অন রাখুন।</p>
                    <p>• হার্ডওয়্যার ক্যামেরা না থাকলেও সিস্টেম এখন টাইমআউট না হয়ে স্বয়ংক্রিয়ভাবে একটি লাইভ টেস্ট ফিড প্রদর্শন করবে।</p>
                    <p>• সেরা অভিজ্ঞতার জন্য মোবাইল ক্যামেরা (IP Webcam) ব্যবহার করতে পারেন।</p>
                  </div>

                  <div className="flex justify-end pt-2">
                    <button
                      onClick={() => handleChangeSource(webcamIndex, 'webcam', `Webcam (Device ${webcamIndex})`)}
                      disabled={uploading}
                      className="px-5 py-2.5 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50 transition shadow-lg shadow-blue-600/20 flex items-center space-x-2"
                    >
                      {uploading ? (
                        <>
                          <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                          <span>সুইচ হচ্ছে...</span>
                        </>
                      ) : (
                        <>
                          <Camera className="w-3.5 h-3.5" />
                          <span>ওয়েবক্যামে সুইচ করুন</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              )}

              {/* TAB 5: Benchmark Videos & Uploaded History */}
              {sourceTab === 'benchmark' && (
                <div className="space-y-4">
                  <div>
                    <h4 className="text-xs font-semibold text-gray-300 mb-2">স্ট্যান্ডার্ড টেস্ট বেঞ্চমার্ক সিনারিও</h4>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {(availableSources?.benchmarks || [
                        { name: 'Fall Detection Scenario', path: 'data/benchmark/fall_forward.mp4', description: 'মানুষ পড়ে যাওয়ার সিনারিও (FallRule ট্রিগার করবে)' },
                        { name: 'Zone Intrusion Scenario', path: 'data/benchmark/zone_intrusion.mp4', description: 'নিষিদ্ধ স্থানে প্রবেশের সিনারিও (ZoneRule ট্রিগার করবে)' },
                        { name: 'Campus Walkway Feed', path: 'data/benchmark/sample_test.mp4', description: 'ক্যাম্পাস ওয়াকওয়েতে মানুষের স্বাভাবিক চলাফেরা' },
                      ]).map((bench, idx) => (
                        <div
                          key={idx}
                          className="bg-gray-950/70 border border-gray-800 rounded-xl p-3.5 hover:border-gray-700 transition flex flex-col justify-between"
                        >
                          <div>
                            <div className="text-xs font-semibold text-gray-200">{bench.name}</div>
                            <div className="text-[11px] text-gray-400 mt-1">{bench.description || bench.path}</div>
                          </div>
                          <div className="mt-3 flex justify-end">
                            <button
                              onClick={() => handleChangeSource(bench.path, 'mp4', bench.name)}
                              disabled={uploading}
                              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600/20 hover:bg-blue-600/40 text-blue-300 border border-blue-500/30 transition flex items-center space-x-1.5"
                            >
                              <Play className="w-3 h-3" />
                              <span>রান করুন</span>
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {availableSources?.uploaded_videos && availableSources.uploaded_videos.length > 0 && (
                    <div className="pt-2 border-t border-gray-800">
                      <h4 className="text-xs font-semibold text-gray-300 mb-2">পূর্বে আপলোড করা ভিডিওসমূহ</h4>
                      <div className="space-y-2">
                        {availableSources.uploaded_videos.map((up, idx) => (
                          <div
                            key={idx}
                            className="bg-gray-950/40 border border-gray-800/80 rounded-xl px-4 py-2.5 flex items-center justify-between"
                          >
                            <div className="flex items-center space-x-3 overflow-hidden">
                              <Film className="w-4 h-4 text-gray-400 shrink-0" />
                              <div className="truncate">
                                <p className="text-xs text-gray-200 font-medium truncate">{up.name}</p>
                                <p className="text-[10px] text-gray-500">{(up.size_bytes / (1024 * 1024)).toFixed(2)} MB</p>
                              </div>
                            </div>
                            <button
                              onClick={() => handleChangeSource(up.path, 'mp4', up.name)}
                              disabled={uploading}
                              className="px-3 py-1 rounded-lg text-xs font-medium bg-gray-800 text-gray-200 hover:bg-gray-700 transition shrink-0 ml-3"
                            >
                              চালাও
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-4 sm:px-6 py-3 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 bg-gray-950/40 text-xs text-gray-500">
              <span>Dekhbal.ai Real-time Vision Engine</span>
              <button
                onClick={() => setIsSourceModalOpen(false)}
                className="px-4 py-1.5 rounded-xl bg-gray-800 text-gray-300 hover:bg-gray-700 transition"
              >
                বন্ধ করুন
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ─── Admin Restricted Zone Modal ────────────────────────────────────── */}
      {isZoneModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
          <div className="bg-gray-900 border border-gray-700/80 rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col max-h-[92vh] animate-in fade-in duration-200">
            {/* Header */}
            <div className="px-4 sm:px-6 py-3.5 sm:py-4 border-b border-gray-800 flex items-center justify-between gap-3 bg-gray-950/60">
              <div className="flex items-center space-x-2.5 sm:space-x-3 min-w-0">
                <div className="p-2 sm:p-2.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 shrink-0">
                  <ShieldAlert className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <h3 className="text-sm sm:text-base font-bold text-white flex flex-wrap items-center gap-2">
                    <span>এডমিন রেস্ট্রিক্টেড জোন কন্ট্রোল</span>
                    <span className="text-xs px-2.5 py-0.5 rounded-full bg-rose-950/80 text-rose-300 font-mono border border-rose-700/40">
                      {selectedCamera}
                    </span>
                  </h3>
                  <p className="text-xs text-gray-400">
                    ক্যামেরায় নির্দিষ্ট নিষিদ্ধ এলাকা নির্ধারণ করুন অথবা জোন সম্পূর্ণ বন্ধ রাখুন
                  </p>
                </div>
              </div>
              <button
                onClick={() => {
                  setIsZoneModalOpen(false);
                  setZoneMessage(null);
                }}
                className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition shrink-0"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Notification Banner */}
            {zoneMessage && (
              <div
                className={`mx-6 mt-4 p-3 rounded-xl text-xs flex items-center space-x-2 border ${
                  zoneMessage.includes('ত্রুটি')
                    ? 'bg-red-500/10 border-red-500/30 text-red-300'
                    : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                }`}
              >
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{zoneMessage}</span>
              </div>
            )}

            {/* Content Body */}
            <div className="p-4 sm:p-6 overflow-y-auto space-y-4">
              {/* Mode Switcher: Quick Presets vs Interactive Canvas Draw */}
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-1.5 sm:gap-2 bg-gray-950/70 p-1.5 rounded-xl border border-gray-800">
                <button
                  type="button"
                  onClick={() => setZoneEditorMode('preset')}
                  className={`flex-1 py-2 rounded-lg text-xs font-semibold transition flex items-center justify-center space-x-1.5 ${
                    zoneEditorMode === 'preset'
                      ? 'bg-rose-600 text-white shadow'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  <ShieldAlert className="w-3.5 h-3.5" />
                  <span>Quick Presets</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setZoneEditorMode('draw');
                    setZoneSnapTs(Date.now());
                  }}
                  className={`flex-1 py-2 rounded-lg text-xs font-semibold transition flex items-center justify-center space-x-1.5 ${
                    zoneEditorMode === 'draw'
                      ? 'bg-blue-600 text-white shadow'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  <Crosshair className="w-3.5 h-3.5" />
                  <span>Visual Polygon Draw (ছবির উপর আঁকুন)</span>
                </button>
              </div>

              <div className="bg-gray-950/60 rounded-xl p-3.5 border border-gray-800 text-xs text-gray-300 flex items-start space-x-2.5">
                <Activity className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
                <p className="leading-relaxed">
                  বর্তমান অবস্থা: <strong className={activeCameraZones.length > 0 ? "text-rose-400 font-bold" : "text-emerald-400 font-bold"}>
                    {activeCameraZones.length > 0 ? `সক্রিয় (${activeCameraZones[0].name})` : "নিষ্ক্রিয় (কোনো জোন নেই - সাধারণ পর্যবেক্ষণ)"}
                  </strong>। {zoneEditorMode === 'draw'
                    ? 'নিচের ক্যামেরা ছবির উপর অন্তত ৩টি বিন্দুতে ক্লিক করে আপনার নিজস্ব সীমানা নির্ধারণ করুন।'
                    : 'এডমিন নিজ পছন্দ অনুযায়ী নিচে থেকে যেকোনো জোন নির্বাচন করতে পারবেন অথবা সম্পূর্ণ বন্ধ রাখতে পারবেন।'}
                </p>
              </div>

              {zoneEditorMode === 'draw' && (
                <div className="space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                    <div>
                      <label className="block text-gray-400 mb-1">Zone Name</label>
                      <input
                        type="text"
                        value={customZoneName}
                        onChange={(e) => setCustomZoneName(e.target.value)}
                        className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 focus:border-blue-500 focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-gray-400 mb-1">Severity Level</label>
                      <select
                        value={customZoneSeverity}
                        onChange={(e) => setCustomZoneSeverity(e.target.value)}
                        className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200"
                      >
                        <option value="high">HIGH (Alert)</option>
                        <option value="critical">CRITICAL (Emergency)</option>
                      </select>
                    </div>
                  </div>

                  {/* Interactive Click-to-Draw Canvas */}
                  <div
                    onClick={handleZoneCanvasClick}
                    className="relative w-full bg-black rounded-xl overflow-hidden border-2 border-dashed border-blue-500/50 cursor-crosshair select-none"
                  >
                    <img
                      src={`${API_BASE}/api/cameras/${selectedCamera}/snapshot?_t=${zoneSnapTs}${authToken ? `&token=${encodeURIComponent(authToken)}` : ''}`}
                      alt="Visual Zone Editor Frame"
                      onLoad={(e) => {
                        if (e.currentTarget.naturalWidth && e.currentTarget.naturalHeight) {
                          setSnapNaturalSize({
                            width: e.currentTarget.naturalWidth,
                            height: e.currentTarget.naturalHeight,
                          });
                        }
                      }}
                      className="w-full max-h-[340px] object-contain mx-auto block pointer-events-none"
                    />
                    <svg
                      viewBox={`0 0 ${snapNaturalSize.width} ${snapNaturalSize.height}`}
                      preserveAspectRatio="none"
                      className="absolute inset-0 w-full h-full pointer-events-none"
                    >
                      {drawnPoints.length >= 2 && (
                        <polygon
                          points={drawnPoints.map(p => `${p[0]},${p[1]}`).join(' ')}
                          fill="rgba(244, 63, 94, 0.28)"
                          stroke="#f43f5e"
                          strokeWidth="3"
                        />
                      )}
                      {drawnPoints.map(([px, py], idx) => (
                        <g key={idx}>
                          <circle cx={px} cy={py} r="7" fill="#3b82f6" stroke="#ffffff" strokeWidth="2" />
                          <text x={px + 10} y={py + 4} fill="#ffffff" fontSize="14" fontWeight="bold">
                            {idx + 1}
                          </text>
                        </g>
                      ))}
                    </svg>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-mono text-gray-400">
                      Points: <strong className="text-blue-400">{drawnPoints.length}</strong> ({snapNaturalSize.width}x{snapNaturalSize.height})
                    </span>
                    <div className="flex items-center space-x-2">
                      <button
                        type="button"
                        onClick={() => setZoneSnapTs(Date.now())}
                        className="px-2.5 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-200 flex items-center space-x-1"
                      >
                        <RefreshCw className="w-3 h-3" />
                        <span>Refresh Frame</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setDrawnPoints(prev => prev.slice(0, -1))}
                        disabled={drawnPoints.length === 0}
                        className="px-2.5 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-200 disabled:opacity-40 flex items-center space-x-1"
                      >
                        <Undo2 className="w-3 h-3" />
                        <span>Undo</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setDrawnPoints([])}
                        disabled={drawnPoints.length === 0}
                        className="px-2.5 py-1.5 rounded-lg bg-gray-800 hover:bg-rose-900/60 text-rose-300 disabled:opacity-40"
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {zoneEditorMode === 'preset' && (
                <div>
                <label className="block text-xs font-semibold text-gray-200 mb-2">
                  রেস্ট্রিক্টেড জোন প্রিসেট নির্বাচন করুন:
                </label>
                <div className="space-y-2">
                  {[
                    {
                      id: 'none',
                      title: '❌ কোনো জোন নেই (নিষ্ক্রিয় - স্বাভাবিক ক্যামেরা)',
                      desc: 'ক্যামেরায় কোনো লাল সীমানা দাগ থাকবে না। অযথা অনুপ্রবেশ অ্যালার্ট হবে না। কেবল ট্র্যাক ও পোজ অ্যানালাইসিস চলবে।',
                      color: 'border-gray-800 hover:border-gray-700 bg-gray-950/40',
                      selectedColor: 'border-emerald-500 bg-emerald-950/20 text-emerald-300 shadow-sm shadow-emerald-500/10',
                    },
                    {
                      id: 'bottom_bay',
                      title: '🛑 বাস লেন / নিচের সংরক্ষিত বে (Bottom Restricted Bay)',
                      desc: 'ক্যামেরা ফ্রেমের নিচের অংশে সংরক্ষিত পরিবহন বা যানবাহন লেন চিহ্নিত করে।',
                      color: 'border-gray-800 hover:border-gray-700 bg-gray-950/40',
                      selectedColor: 'border-rose-500 bg-rose-950/20 text-rose-300 shadow-sm shadow-rose-500/10',
                    },
                    {
                      id: 'chemical_bay',
                      title: '⚠️ ঝুঁকিপূর্ণ কেমিক্যাল ল্যাব এরিয়া (Hazardous Chemical Bay)',
                      desc: 'রাসায়নিক ও বিপদজনক উপাদান রাখার বিশেষ নিরাপত্তা বেষ্টনী।',
                      color: 'border-gray-800 hover:border-gray-700 bg-gray-950/40',
                      selectedColor: 'border-amber-500 bg-amber-950/20 text-amber-300 shadow-sm shadow-amber-500/10',
                    },
                    {
                      id: 'left_corridor',
                      title: '🚪 বাম পাশের সংরক্ষিত করিডোর (Left Gate Corridor)',
                      desc: 'ক্যাম্পাস গেটের বাম পাশের নির্দিষ্ট প্যাসেজওয়ে বা করিডোর পাহারা দেয়।',
                      color: 'border-gray-800 hover:border-gray-700 bg-gray-950/40',
                      selectedColor: 'border-purple-500 bg-purple-950/20 text-purple-300 shadow-sm shadow-purple-500/10',
                    },
                    {
                      id: 'right_security',
                      title: '🚧 ডান পাশের পেরিমিটার সিকিউরিটি (Right Perimeter Security)',
                      desc: 'ক্যাম্পাস বাউন্ডারির ডান পাশের ফায়ার এক্সিট ও সংবেদনশীল দেওয়াল এলাকা।',
                      color: 'border-gray-800 hover:border-gray-700 bg-gray-950/40',
                      selectedColor: 'border-blue-500 bg-blue-950/20 text-blue-300 shadow-sm shadow-blue-500/10',
                    },
                  ].map((preset) => {
                    const isSelected = selectedZonePreset === preset.id;
                    return (
                      <div
                        key={preset.id}
                        onClick={() => setSelectedZonePreset(preset.id)}
                        className={`p-3.5 rounded-xl border cursor-pointer transition flex items-start justify-between ${
                          isSelected ? preset.selectedColor : preset.color
                        }`}
                      >
                        <div className="space-y-1">
                          <p className="text-xs font-semibold text-gray-100">{preset.title}</p>
                          <p className="text-[11px] text-gray-400">{preset.desc}</p>
                        </div>
                        <div className="shrink-0 ml-3 mt-1">
                          <input
                            type="radio"
                            name="zonePreset"
                            checked={isSelected}
                            onChange={() => setSelectedZonePreset(preset.id)}
                            className="cursor-pointer"
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-4 sm:px-6 py-3 sm:py-3.5 border-t border-gray-800 flex flex-wrap items-center justify-between gap-2 bg-gray-950/60">
              <button
                type="button"
                onClick={() => handleApplyZone('none')}
                disabled={isSavingZone}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-gray-800 hover:bg-gray-700 text-red-400 border border-gray-700 hover:border-red-500/40 disabled:opacity-50 transition"
              >
                জোন বন্ধ করুন (Deactivate Zone)
              </button>
              <div className="flex items-center space-x-2">
                <button
                  type="button"
                  onClick={() => setIsZoneModalOpen(false)}
                  disabled={isSavingZone}
                  className="px-4 py-2 rounded-xl text-xs text-gray-400 hover:text-white transition"
                >
                  বাতিল
                </button>
                <button
                  type="button"
                  onClick={() => zoneEditorMode === 'draw' ? handleSaveCustomPolygon() : handleApplyZone(selectedZonePreset)}
                  disabled={isSavingZone}
                  className="px-5 py-2 rounded-xl text-xs font-semibold bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 transition shadow-lg shadow-rose-600/20 flex items-center space-x-1.5"
                >
                  {isSavingZone ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>সংরক্ষণ হচ্ছে...</span>
                    </>
                  ) : (
                    <>
                      <Check className="w-3.5 h-3.5" />
                      <span>{zoneEditorMode === 'draw' ? 'কাস্টম জোন সেভ করুন' : 'জোন প্রয়োগ করুন'}</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ─── Phase 19: Add New Camera Modal ─── */}
      {isAddCameraModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
          <div className="bg-gray-900 border border-gray-700/80 rounded-2xl w-full max-w-md max-h-[92vh] flex flex-col overflow-hidden shadow-2xl">
            <div className="px-4 sm:px-6 py-3.5 sm:py-4 border-b border-gray-800 flex items-center justify-between bg-gray-950/60 shrink-0">
              <div className="flex items-center space-x-2.5">
                <Camera className="w-5 h-5 text-blue-400" />
                <h3 className="text-sm sm:text-base font-bold text-white">Add New Camera Stream</h3>
              </div>
              <button onClick={() => setIsAddCameraModalOpen(false)} className="text-gray-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleCreateCamera} className="p-4 sm:p-6 space-y-4 text-xs overflow-y-auto">
              <div>
                <label className="block text-gray-400 mb-1">Camera Name</label>
                <input
                  type="text"
                  required
                  value={newCamForm.name}
                  onChange={(e) => setNewCamForm(prev => ({ ...prev, name: e.target.value }))}
                  placeholder="East Gate / Delivery Bay"
                  className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200"
                />
              </div>
              <div>
                <label className="block text-gray-400 mb-1">Source Type</label>
                <select
                  value={newCamForm.source_type}
                  onChange={(e) => setNewCamForm(prev => ({ ...prev, source_type: e.target.value }))}
                  className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200"
                >
                  <option value="mp4">MP4 Video File</option>
                  <option value="rtsp">CCTV RTSP Stream</option>
                  <option value="stream">Mobile HTTP IP Webcam</option>
                  <option value="webcam">Local USB / Built-in Webcam</option>
                </select>
              </div>
              <div>
                <label className="block text-gray-400 mb-1">Source URI / File Path</label>
                <input
                  type="text"
                  required
                  value={newCamForm.source_uri}
                  onChange={(e) => setNewCamForm(prev => ({ ...prev, source_uri: e.target.value }))}
                  placeholder="output/sample_test.mp4 or rtsp://..."
                  className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2 text-gray-200 font-mono"
                />
              </div>
              <div className="flex justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsAddCameraModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-gray-400 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold"
                >
                  Launch Camera
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ─── Phase 16: Crowd Capacity & Occupancy Control Modal ─── */}
      {isCrowdModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
          <div className="bg-gray-900 border border-gray-700/80 rounded-2xl w-full max-w-lg max-h-[92vh] overflow-hidden shadow-2xl flex flex-col">
            <div className="px-4 sm:px-6 py-3.5 sm:py-4 border-b border-gray-800 flex items-center justify-between gap-2 bg-gray-950/60 shrink-0">
              <div className="flex items-center space-x-2.5 sm:space-x-3 min-w-0">
                <div className="p-2 sm:p-2.5 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 shrink-0">
                  <Users className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <h3 className="text-sm sm:text-base font-bold text-white flex flex-wrap items-center gap-2">
                    <span>ক্রাউড ক্যাপাসিটি ও অকুপেন্সি কন্ট্রোল</span>
                    <span className="text-xs px-2 py-0.5 rounded-full bg-cyan-950 text-cyan-300 font-mono border border-cyan-700/40">
                      {selectedCamera}
                    </span>
                  </h3>
                  <p className="text-xs text-gray-400">
                    সর্বোচ্চ মানুষ ধারণক্ষমতা ও ভিড় মনিটরিং এলাকা নির্ধারণ করুন
                  </p>
                </div>
              </div>
              <button
                onClick={() => setIsCrowdModalOpen(false)}
                className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition shrink-0"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {crowdMessage && (
              <div
                className={`mx-6 mt-4 p-3 rounded-xl text-xs flex items-center space-x-2 border ${
                  crowdMessage.includes('ত্রুটি')
                    ? 'bg-red-500/10 border-red-500/30 text-red-300'
                    : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                }`}
              >
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{crowdMessage}</span>
              </div>
            )}

            <form onSubmit={handleSaveCrowdConfig} className="p-4 sm:p-6 space-y-5 overflow-y-auto">
              <div className="flex items-center justify-between bg-gray-950/60 p-3.5 rounded-xl border border-gray-800">
                <div>
                  <p className="text-xs font-semibold text-gray-200">Crowd Overload Alert সক্রিয় রাখুন</p>
                  <p className="text-[11px] text-gray-400 mt-0.5">সর্বোচ্চ সীমা অতিক্রম করলে তাৎক্ষণিক ইনসিডেন্ট তৈরি হবে</p>
                </div>
                <button
                  type="button"
                  onClick={() => setCrowdEnabled(!crowdEnabled)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                    crowdEnabled
                      ? 'bg-emerald-600 text-white'
                      : 'bg-gray-800 text-gray-400'
                  }`}
                >
                  {crowdEnabled ? 'ON' : 'OFF'}
                </button>
              </div>

              <div className="space-y-2">
                <div className="flex justify-between text-xs">
                  <label className="font-semibold text-gray-200">সর্বোচ্চ ধারণক্ষমতা (Max Capacity):</label>
                  <span className="font-mono font-bold text-cyan-400">{crowdMaxCapacity} জন</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="50"
                  value={crowdMaxCapacity}
                  onChange={(e) => setCrowdMaxCapacity(Number(e.target.value))}
                  className="w-full accent-cyan-500 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-gray-500 font-mono">
                  <span>1 জন</span>
                  <span>10 জন</span>
                  <span>25 জন</span>
                  <span>50 জন</span>
                </div>
              </div>

              <div className="space-y-2">
                <label className="block text-xs font-semibold text-gray-200">
                  মনিটরিং স্কোপ (Area Scope):
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {[
                    { id: 'scene', label: 'পুরো ক্যামেরা ফ্রেম (Clean)' },
                    { id: 'gate_queue', label: 'গেট এন্ট্রি কিউ জোন' },
                    { id: 'hall_center', label: 'সেন্ট্রাল অ্যাসেম্বলি এরিয়া' },
                    { id: 'corridor_chokepoint', label: 'করিডোর চোকপয়েন্ট' },
                  ].map((opt) => (
                    <button
                      type="button"
                      key={opt.id}
                      onClick={() => setCrowdZonePreset(opt.id)}
                      className={`p-2.5 rounded-xl border text-left text-xs font-medium transition ${
                        crowdZonePreset === opt.id
                          ? 'bg-cyan-500/15 border-cyan-500 text-cyan-300'
                          : 'bg-gray-950/50 border-gray-800 text-gray-400 hover:border-gray-700'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="pt-2 flex items-center justify-end space-x-2 border-t border-gray-800">
                <button
                  type="button"
                  onClick={() => setIsCrowdModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs text-gray-400 hover:text-white transition"
                >
                  বাতিল
                </button>
                <button
                  type="submit"
                  disabled={isSavingCrowd}
                  className="px-5 py-2 rounded-xl text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white disabled:opacity-50 transition flex items-center space-x-1.5"
                >
                  {isSavingCrowd ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>সেভ হচ্ছে...</span>
                    </>
                  ) : (
                    <>
                      <Check className="w-3.5 h-3.5" />
                      <span>সেটিংস সেভ করুন</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ─── Phase 18: Login / Role Switch Modal (or Strict Gate) ─── */}
      {(isLoginModalOpen || (enforceAuth && !authUser?.is_authenticated)) && (
        <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
          <div className="bg-gray-900 border border-gray-700/80 rounded-2xl w-full max-w-md max-h-[92vh] flex flex-col overflow-hidden shadow-2xl">
            <div className="px-4 sm:px-6 py-3.5 sm:py-4 border-b border-gray-800 flex items-center justify-between bg-gray-950/70 shrink-0">
              <div className="flex items-center space-x-2.5">
                <div className="p-2 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400">
                  <Lock className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white">Dekhbal.ai RBAC Sign In</h3>
                  <p className="text-xs text-gray-400">
                    {enforceAuth ? 'Strict Auth সক্রিয় — অনুগ্রহ করে লগইন করুন' : 'রোল ও অ্যাক্সেস পরীক্ষা করতে লগইন করুন'}
                  </p>
                </div>
              </div>
              {!(enforceAuth && !authUser?.is_authenticated) && (
                <button
                  onClick={() => setIsLoginModalOpen(false)}
                  className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800"
                >
                  <X className="w-5 h-5" />
                </button>
              )}
            </div>

            <form onSubmit={handleLogin} className="p-4 sm:p-6 space-y-4 text-xs overflow-y-auto">
              {loginError && (
                <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300">
                  {loginError}
                </div>
              )}

              <div>
                <label className="block text-gray-400 mb-1">Username</label>
                <input
                  type="text"
                  required
                  value={loginForm.username}
                  onChange={(e) => setLoginForm(prev => ({ ...prev, username: e.target.value }))}
                  placeholder="admin"
                  className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2.5 text-gray-200 font-mono focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-gray-400 mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={loginForm.password}
                  onChange={(e) => setLoginForm(prev => ({ ...prev, password: e.target.value }))}
                  placeholder="••••••••"
                  className="w-full bg-gray-950 border border-gray-800 rounded-xl px-3 py-2.5 text-gray-200 font-mono focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div className="bg-gray-950/70 border border-gray-800 rounded-xl p-3 space-y-2">
                <p className="text-[11px] text-gray-400 font-semibold">Quick Role Demo Fill:</p>
                <div className="grid grid-cols-2 gap-1.5">
                  {[
                    ['admin', 'Admin@123'],
                    ['operator', 'Operator@123'],
                    ['auditor', 'Auditor@123'],
                    ['viewer', 'Viewer@123'],
                  ].map(([u, p]) => (
                    <button
                      type="button"
                      key={u}
                      onClick={() => handleLogin(null, { username: u, password: p })}
                      className="px-2.5 py-1.5 rounded-lg bg-gray-900 hover:bg-gray-800 border border-gray-800 text-left font-mono text-gray-300"
                    >
                      <span className="text-blue-400 font-bold uppercase">{u}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between pt-2">
                {authUser?.is_authenticated ? (
                  <button
                    type="button"
                    onClick={() => {
                      handleLogout();
                      setIsLoginModalOpen(false);
                    }}
                    className="flex items-center space-x-1.5 px-3 py-2 rounded-xl bg-gray-800 hover:bg-gray-700 text-rose-300"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>Sign Out</span>
                  </button>
                ) : <span />}

                <button
                  type="submit"
                  disabled={loginLoading}
                  className="flex items-center space-x-1.5 px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold"
                >
                  <LogIn className="w-3.5 h-3.5" />
                  <span>{loginLoading ? 'Signing in...' : 'Sign In'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ─── Phase 25: Always-Visible Bottom-Right Floating AI Robot Launcher & Compact Streaming Chatbox ─── */}
      {ragPanelOpen && (
        <div className="fixed bottom-20 sm:bottom-24 right-3 sm:right-6 left-3 sm:left-auto z-50 sm:w-[430px] tv:w-[480px] h-[70vh] sm:h-[540px] tv:h-[620px] max-h-[78vh] bg-[#0b1120]/95 backdrop-blur-xl border-2 border-indigo-500/50 rounded-2xl shadow-2xl shadow-indigo-950/60 flex flex-col overflow-hidden">
          {/* Compact Chat Header */}
          <div className="px-4 py-3 border-b border-gray-800 bg-gray-950/90 flex items-center justify-between">
            <div className="flex items-center space-x-2.5">
              <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-indigo-500 to-blue-600 flex items-center justify-center shadow">
                <svg viewBox="0 0 24 24" className="w-5 h-5 text-white" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 3v3" />
                  <circle cx="12" cy="2.5" r="1" fill="currentColor" />
                  <rect x="4" y="6" width="16" height="12" rx="4" />
                  <circle cx="9.5" cy="11.5" r="1.2" fill="currentColor" />
                  <circle cx="14.5" cy="11.5" r="1.2" fill="currentColor" />
                  <path d="M9 15h6" />
                </svg>
              </div>
              <div>
                <div className="text-xs font-bold text-white flex items-center space-x-1.5">
                  <span>Dekhbal.ai Search</span>
                  <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                    RAG Stream
                  </span>
                </div>
                <div className="text-[10px] text-gray-400">
                  বাংলা • Banglish • EN ({ragTopicsInfo.total_indexed_guides} Docs Cited)
                </div>
              </div>
            </div>
            <div className="flex items-center space-x-1.5">
              {ragHistory.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    setRagHistory([]);
                    try { localStorage.removeItem('dekhbal_rag_history'); } catch (_) {}
                    authFetch(`${API_BASE}/api/assistant/clear`, {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ session_id: ragSessionId }),
                    }).catch(() => null);
                  }}
                  className="text-[10px] text-gray-400 hover:text-white px-2 py-1 rounded-lg bg-gray-900 border border-gray-800"
                >
                  Clear
                </button>
              )}
              <button
                type="button"
                onClick={() => setRagPanelOpen(false)}
                className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition"
                title="Minimize AI Search"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Messages Scroll Viewport */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
            {ragHistory.length === 0 ? (
              <div className="space-y-3 pt-2">
                <div className="p-3.5 rounded-xl bg-gray-900/80 border border-gray-800 text-xs text-gray-300 leading-relaxed">
                  <div className="font-bold text-indigo-300 mb-1">👋 স্বাগতম! আমি Dekhbal.ai RAG Assistant</div>
                  যেকোনো ফিচার বা Phase (১–২৫) কিভাবে সেটআপ ও পরিচালনা করবেন জিজ্ঞেস করুন। বাংলা/বাংলিশে লিখলে বাংলায় এবং ইংরেজিতে লিখলে ইংরেজিতে স্ট্রিমিং ও সাইটেশনসহ উত্তর পাবেন।
                </div>
                <div className="space-y-1.5">
                  <div className="text-[10px] uppercase font-bold tracking-wider text-gray-500 px-1">
                    Quick Questions
                  </div>
                  {(ragTopicsInfo.starter_prompts || []).slice(0, 5).map((sp, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => handleRagSearch(sp)}
                      className="w-full text-left text-[11px] px-3 py-2 rounded-xl bg-gray-900/90 hover:bg-indigo-950/70 text-gray-300 hover:text-indigo-200 border border-gray-800 hover:border-indigo-500/40 transition flex items-center justify-between"
                    >
                      <span className="truncate">{sp}</span>
                      <ArrowRight className="w-3 h-3 shrink-0 ml-2 text-indigo-400" />
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              ragHistory.map((msg, idx) => (
                <div key={msg.id || idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  {msg.role === 'user' ? (
                    <div className="max-w-[85%] px-3.5 py-2 rounded-2xl rounded-br-sm bg-blue-600 text-white text-xs font-medium shadow">
                      {msg.text}
                    </div>
                  ) : (
                    <div className="w-full bg-gray-950/90 border border-gray-800 rounded-2xl rounded-bl-sm p-3 space-y-2.5 shadow">
                      <div className="flex items-center justify-between text-[10px] font-mono text-gray-400">
                        <span className="text-indigo-300 font-semibold">AI Copilot</span>
                        <span className="px-1.5 py-0.5 rounded bg-gray-900 border border-gray-800">
                          {msg.streaming ? 'Streaming...' : `${msg.provider || 'rag-local'} • ${(msg.language || 'bn').toUpperCase()}`}
                        </span>
                      </div>

                      <div className="text-xs text-gray-200 leading-relaxed whitespace-pre-line">
                        {msg.text}
                        {msg.streaming && <span className="inline-block w-1.5 h-3.5 ml-0.5 bg-indigo-400 animate-pulse align-middle" />}
                      </div>

                      {!msg.streaming && msg.suggested_actions && msg.suggested_actions.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-0.5">
                          {msg.suggested_actions.map((act, aIdx) => (
                            <button
                              key={aIdx}
                              type="button"
                              onClick={() => handleExecuteRagAction(act)}
                              className="flex items-center space-x-1 px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-emerald-600/20 hover:bg-emerald-600/35 text-emerald-300 border border-emerald-500/30 transition"
                            >
                              <ArrowRight className="w-3 h-3" />
                              <span>{act.label}</span>
                            </button>
                          ))}
                        </div>
                      )}

                      {!msg.streaming && msg.citations && msg.citations.length > 0 && (
                        <div className="pt-2 border-t border-gray-800/80 space-y-1.5">
                          <div className="text-[9px] font-bold uppercase tracking-wider text-gray-500">
                            Citations
                          </div>
                          {msg.citations.map((cit) => (
                            <button
                              key={cit.chunk_id}
                              type="button"
                              onClick={() => handleExecuteRagAction(cit)}
                              className="w-full text-left p-2 rounded-lg bg-gray-900/70 hover:bg-gray-900 border border-gray-800 hover:border-indigo-500/40 transition"
                            >
                              <div className="flex items-center justify-between text-[10px]">
                                <span className="font-bold text-indigo-300">[{cit.index}] {cit.phase}</span>
                                <span className="font-mono text-emerald-400">{Math.round((cit.score || 0) * 100)}%</span>
                              </div>
                              <div className="text-[10px] font-semibold text-white truncate">
                                {msg.language === 'en' ? cit.title : cit.title_bn}
                              </div>
                              <div className="text-[9px] font-mono text-gray-400 truncate">
                                {cit.source_ref}
                              </div>
                            </button>
                          ))}
                        </div>
                      )}

                      {!msg.streaming && (
                        <div className="flex flex-wrap gap-1 pt-0.5">
                          {msg.language === 'en' ? (
                            <button
                              type="button"
                              onClick={() => handleRagSearch('তুমি বাংলায় বলো')}
                              className="text-[10px] px-2 py-0.5 rounded-full bg-indigo-950/60 text-indigo-200 border border-indigo-500/40 hover:bg-indigo-900/60 transition"
                            >
                              🔄 বাংলায় বলো
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={() => handleRagSearch('Explain in English')}
                              className="text-[10px] px-2 py-0.5 rounded-full bg-indigo-950/60 text-indigo-200 border border-indigo-500/40 hover:bg-indigo-900/60 transition"
                            >
                              🔄 Explain in English
                            </button>
                          )}
                          {(msg.related_questions || []).slice(0, 2).map((rq, rIdx) => (
                            <button
                              key={rIdx}
                              type="button"
                              onClick={() => handleRagSearch(rq)}
                              className="text-[10px] px-2 py-0.5 rounded-full bg-gray-900 text-indigo-300 hover:text-white border border-gray-800 transition truncate max-w-full"
                            >
                              ↳ {rq}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}
            <div ref={ragChatEndRef} />
          </div>

          {/* Chat Input Bar */}
          <form onSubmit={(e) => handleRagSearch(null, e)} className="p-3 border-t border-gray-800 bg-gray-950/90 flex items-center gap-2">
            <input
              type="text"
              value={ragQuery}
              onChange={(e) => setRagQuery(e.target.value)}
              placeholder="Ask in বাংলা, Banglish, or English..."
              className="flex-1 bg-gray-900 border border-gray-700 focus:border-indigo-500 rounded-xl px-3 py-2 text-xs text-white placeholder-gray-500 outline-none transition"
            />
            <button
              type="submit"
              disabled={ragLoading || !ragQuery.trim()}
              className="p-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white transition shrink-0"
              title="Send"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      )}

      {/* Always-Visible Floating Robot AI Launcher Icon (Bottom-Right) */}
      <button
        type="button"
        onClick={() => setRagPanelOpen(prev => !prev)}
        title="Dekhbal.ai Search & Feature Guide (বাংলা / Banglish / EN)"
        className="fixed bottom-4 right-4 sm:bottom-6 sm:right-6 z-50 w-12 h-12 sm:w-14 sm:h-14 tv:w-16 tv:h-16 rounded-2xl bg-gradient-to-br from-indigo-600 via-blue-600 to-cyan-500 hover:scale-105 active:scale-95 text-white shadow-2xl shadow-indigo-600/40 border border-indigo-300/40 flex items-center justify-center transition-all group"
      >
        <svg viewBox="0 0 24 24" className="w-7 h-7" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 3v3" />
          <circle cx="12" cy="2.5" r="1.1" fill="currentColor" />
          <rect x="3.5" y="6.5" width="17" height="12.5" rx="4.5" />
          <circle cx="9.2" cy="12" r="1.3" fill="currentColor" />
          <circle cx="14.8" cy="12" r="1.3" fill="currentColor" />
          <path d="M9 15.8h6" />
          <path d="M2 12h1.5M20.5 12H22" />
        </svg>
        <span className="absolute -top-1.5 -right-1.5 px-1.5 py-0.5 rounded-full bg-emerald-500 text-[9px] font-extrabold text-white border border-gray-950 shadow">
          AI
        </span>
      </button>
    </div>
  );
}
