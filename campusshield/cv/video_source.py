"""Dekhbal.ai — Video Source Abstraction

Plan Part 9: বিভিন্ন ভিডিও সোর্স (MP4, Webcam, RTSP) থেকে ফ্রেম পড়ার জন্য
unified interface। ভবিষ্যতে নতুন সোর্স যোগ করতে শুধু নতুন class বানালেই হবে।
"""

from abc import ABC, abstractmethod
from pathlib import Path
import time
import urllib.parse

import cv2
import numpy as np
from loguru import logger


class VideoSource(ABC):
    """Base class — সব video source এই interface follow করবে"""

    @abstractmethod
    def open(self) -> bool:
        """সোর্স খোলো। সফল হলে True।"""
        ...

    @abstractmethod
    def read_frame(self) -> np.ndarray | None:
        """পরবর্তী ফ্রেম পড়ো। ফ্রেম না পেলে None।"""
        ...

    @abstractmethod
    def release(self) -> None:
        """সোর্স বন্ধ করো, resource মুক্ত করো।"""
        ...

    @property
    @abstractmethod
    def fps(self) -> float:
        """Source FPS।"""
        ...

    @property
    @abstractmethod
    def frame_size(self) -> tuple[int, int]:
        """(width, height) tuple।"""
        ...

    @property
    @abstractmethod
    def is_opened(self) -> bool:
        """সোর্স খোলা আছে কি না।"""
        ...

    @property
    @abstractmethod
    def source_type(self) -> str:
        """সোর্সের ধরন: 'mp4', 'webcam', 'rtsp'"""
        ...

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()

    def __iter__(self):
        """ফ্রেম iterate করার জন্য — for frame in source: ..."""
        while self.is_opened:
            frame = self.read_frame()
            if frame is None:
                break
            yield frame


class MP4Source(VideoSource):
    """লোকাল MP4/ভিডিও ফাইল থেকে ফ্রেম পড়া"""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._cap: cv2.VideoCapture | None = None
        if not self.path.exists():
            raise FileNotFoundError(f"ভিডিও ফাইল পাওয়া যায়নি: {self.path}")

    def open(self) -> bool:
        self._cap = cv2.VideoCapture(str(self.path))
        opened = self._cap.isOpened()
        if opened:
            logger.info(f"MP4 সোর্স খোলা হয়েছে: {self.path.name} "
                        f"({self.frame_size[0]}x{self.frame_size[1]} @ {self.fps:.1f}fps)")
        else:
            logger.error(f"MP4 সোর্স খুলতে ব্যর্থ: {self.path}")
        return opened

    def read_frame(self) -> np.ndarray | None:
        if self._cap is None or not self._cap.isOpened():
            return None
        ret, frame = self._cap.read()
        return frame if ret else None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            logger.info(f"MP4 সোর্স বন্ধ: {self.path.name}")
            self._cap = None

    @property
    def fps(self) -> float:
        if self._cap is None:
            return 0.0
        return self._cap.get(cv2.CAP_PROP_FPS) or 30.0

    @property
    def frame_size(self) -> tuple[int, int]:
        if self._cap is None:
            return (0, 0)
        w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return (w, h)

    @property
    def is_opened(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    @property
    def source_type(self) -> str:
        return "mp4"

    @property
    def total_frames(self) -> int:
        if self._cap is None:
            return 0
        return int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))

    @property
    def current_frame(self) -> int:
        if self._cap is None:
            return 0
        return int(self._cap.get(cv2.CAP_PROP_POS_FRAMES))


class WebcamSource(VideoSource):
    """Webcam থেকে লাইভ ফ্রেম পড়া (Multi-backend DirectShow/MSMF & Fallback Support)"""

    def __init__(self, index: int | str = 0):
        try:
            self.index = int(index)
        except Exception:
            self.index = 0
        self._cap: cv2.VideoCapture | None = None
        self._is_simulated = False
        self._sim_frame_count = 0

    def open(self) -> bool:
        # ১. দ্রুত মাল্টি-ব্যাকএন্ড ট্রাই (DirectShow, MSMF, Default)
        candidates = [
            (self.index, cv2.CAP_DSHOW),
            (self.index, cv2.CAP_MSMF),
            (self.index, cv2.CAP_ANY),
        ]
        if self.index == 0:
            candidates.extend([(1, cv2.CAP_DSHOW), (1, cv2.CAP_MSMF), (1, cv2.CAP_ANY)])

        for idx, api in candidates:
            try:
                cap = cv2.VideoCapture(idx, api)
                if cap.isOpened():
                    ret, frame = cap.read()
                    if ret and frame is not None and frame.size > 0:
                        self._cap = cap
                        self.index = idx
                        self._is_simulated = False
                        logger.success(f"✓ Webcam সফলভাবে খোলা হয়েছে: device={idx} ({frame.shape[1]}x{frame.shape[0]} @ {self.fps:.1f}fps)")
                        return True
                    cap.release()
                else:
                    cap.release()
            except Exception as e:
                logger.debug(f"Webcam open candidate error ({idx}, {api}): {e}")

        # ২. যদি কোনো ফিজিক্যাল হার্ডওয়্যার ক্যামেরা না পাওয়া যায় (উইন্ডোজ ক্যামেরা অ্যাক্সেস ব্লকড বা নেই)
        # সিস্টেম যাতে ক্র্যাশ/টাইমআউট না করে, ডায়াগনস্টিক টেস্ট ফিড চালু করো
        logger.warning(f"Webcam সোর্স (Device {self.index}) হার্ডওয়্যার খুঁজে পাওয়া যায়নি। ডায়াগনস্টিক ফিড চালু হচ্ছে।")
        self._is_simulated = True
        return True

    def read_frame(self) -> np.ndarray | None:
        if self._cap is not None and self._cap.isOpened():
            ret, frame = self._cap.read()
            if ret and frame is not None:
                return frame

        if self._is_simulated:
            self._sim_frame_count += 1
            # 640x480 রেজোলিউশনে রিয়েলটাইম ডায়াগনস্টিক ফিড
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            # টেক্সচার ব্যাকগ্রাউন্ড
            frame[::30, :, :] = (20, 24, 28)
            frame[:, ::30, :] = (20, 24, 28)

            now_str = time.strftime("%Y-%m-%d %H:%M:%S")
            cv2.rectangle(frame, (30, 30), (610, 450), (45, 55, 72), 2)
            cv2.putText(frame, "WEBCAM LIVE SIMULATOR", (50, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 210, 255), 2)
            cv2.putText(frame, f"Device Index: {self.index}  |  {now_str}", (50, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (160, 174, 192), 1)

            cv2.putText(frame, "Status: Physical Camera Not Found or Busy", (50, 170), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 140, 255), 1)
            cv2.putText(frame, "Check Windows Camera Privacy Settings:", (50, 215), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1)
            cv2.putText(frame, "Settings -> Privacy & Security -> Camera (Turn ON)", (50, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (100, 200, 255), 1)

            cv2.putText(frame, "Recommended Alternative:", (50, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 128), 1)
            cv2.putText(frame, "Use 'Mobile Camera' (IP Webcam) or 'Video Upload' above!", (50, 330), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

            cv2.putText(frame, f"Simulated Frames: {self._sim_frame_count} | 25 FPS", (50, 420), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (113, 128, 150), 1)

            time.sleep(0.04)  # 25 FPS পেসিং
            return frame

        return None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            logger.info(f"Webcam সোর্স বন্ধ: index={self.index}")
            self._cap = None
        self._is_simulated = False

    @property
    def fps(self) -> float:
        if self._cap is None:
            return 25.0
        return self._cap.get(cv2.CAP_PROP_FPS) or 25.0

    @property
    def frame_size(self) -> tuple[int, int]:
        if self._cap is None:
            return (640, 480)
        w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return (w, h)

    @property
    def is_opened(self) -> bool:
        return (self._cap is not None and self._cap.isOpened()) or self._is_simulated

    @property
    def source_type(self) -> str:
        return "webcam"


class RTSPSource(VideoSource):
    """RTSP IP camera stream থেকে ফ্রেম পড়া

    MVP-তে fully test না হলেও interface ready রাখা —
    architecture ready থাকাই যথেষ্ট (Plan Part 9)।
    """

    def __init__(self, url: str):
        self.url = url
        self._cap: cv2.VideoCapture | None = None

    def open(self) -> bool:
        # ffmpeg backend ব্যবহার করো RTSP-র জন্য (বেশি stable)
        self._cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
        opened = self._cap.isOpened()
        if opened:
            logger.info(f"RTSP সোর্স খোলা হয়েছে: {self.url[:50]}...")
        else:
            logger.error(f"RTSP সোর্স খুলতে ব্যর্থ: {self.url[:50]}...")
        return opened

    def read_frame(self) -> np.ndarray | None:
        if self._cap is None or not self._cap.isOpened():
            return None
        ret, frame = self._cap.read()
        return frame if ret else None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            logger.info("RTSP সোর্স বন্ধ")
            self._cap = None

    @property
    def fps(self) -> float:
        if self._cap is None:
            return 0.0
        return self._cap.get(cv2.CAP_PROP_FPS) or 25.0

    @property
    def frame_size(self) -> tuple[int, int]:
        if self._cap is None:
            return (0, 0)
        w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return (w, h)

class StreamSource(VideoSource):
    """HTTP / HTTPS / Mobile IP Webcam (e.g. Android IP Webcam app) স্ট্রিম থেকে ফ্রেম পড়া"""

    def __init__(self, url: str):
        self.raw_url = str(url).strip()
        self.url = self.raw_url
        self._cap: cv2.VideoCapture | None = None

    def _get_candidate_urls(self) -> list[str]:
        """ইউজারের দেওয়া URL থেকে সম্ভাব্য কার্যকরী ভিডিও স্ট্রিম এন্ডপয়েন্টগুলোর তালিকা তৈরি করো"""
        raw = self.raw_url.rstrip("/")
        parsed = urllib.parse.urlparse(raw)
        path = parsed.path.strip("/")

        # যদি ইউজার কোনো সাব-পাথ না দেয় (যেমন: http://192.168.10.138:8080)
        # IP Webcam অ্যাপের জন্য /video এবং DroidCam-এর জন্য /video বা /videofeed প্রয়োজন
        if not path:
            base = f"{parsed.scheme}://{parsed.netloc}"
            return [
                f"{base}/video",         # IP Webcam (Android) ডিফল্ট MJPEG স্ট্রিম
                f"{base}/videofeed",     # DroidCam / Generic IP Cam
                f"{base}/video.mjpg",    # MJPEG stream alternate
                f"{base}/mjpegfeed",     # DroidCam alternate
                raw,                     # ইউজারের মূল URL
            ]
        else:
            candidates = [raw]
            if not any(raw.endswith(p) for p in ["/video", "/videofeed", "/video.mjpg", "/mjpegfeed"]):
                candidates.append(f"{raw}/video")
                candidates.append(f"{raw}/videofeed")
            return candidates

    def open(self) -> bool:
        # ১. নেটওয়ার্ক প্রি-ফ্লাইট চেক: হোস্ট এবং পোর্ট ২ সেকেন্ডের মধ্যে রেসপন্স করছে কি না নিশ্চিত করো
        parsed = urllib.parse.urlparse(self.raw_url)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        if host:
            try:
                import socket
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2.0)
                sock.connect((host, port))
                sock.close()
            except Exception as e:
                logger.error(f"IP/Mobile ক্যামেরা হোস্টে সংযোগ ব্যর্থ ({host}:{port}): {e}. নিশ্চিত করুন মোবাইল এবং কম্পিউটার একই WiFi-তে আছে।")
                return False

        candidates = self._get_candidate_urls()
        for cand in candidates:
            logger.info(f"IP/Mobile ক্যামেরা স্ট্রিম খোলার চেষ্টা: {cand}")
            try:
                cap = cv2.VideoCapture(cand)
                if cap.isOpened():
                    # নিশ্চিত করো অন্তত একটি বৈধ ফ্রেম পড়া যায় (যাতে 40KB HTML ওয়েবপেজকে ভিডিও মনে না করে)
                    ret, frame = cap.read()
                    if ret and frame is not None and frame.size > 0:
                        self._cap = cap
                        self.url = cand
                        logger.success(f"✓ IP/Mobile ক্যামেরা সফলভাবে সংযুক্ত হয়েছে: {cand} ({frame.shape[1]}x{frame.shape[0]})")
                        return True
                    cap.release()
                else:
                    cap.release()
            except Exception as ex:
                logger.warning(f"স্ট্রিম প্রার্থীর সাথে সংযোগ ত্রুটি ({cand}): {ex}")

        logger.error(f"IP/Mobile ক্যামেরা সোর্স খুলতে ব্যর্থ: {self.raw_url} (কোনো স্ট্রিম এন্ডপয়েন্টে ভিডিও পাওয়া যায়নি)")
        return False

    def read_frame(self) -> np.ndarray | None:
        if self._cap is None or not self._cap.isOpened():
            return None
        ret, frame = self._cap.read()
        return frame if ret else None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            logger.info("IP/Mobile ক্যামেরা সোর্স বন্ধ")
            self._cap = None

    @property
    def fps(self) -> float:
        if self._cap is None:
            return 0.0
        return self._cap.get(cv2.CAP_PROP_FPS) or 25.0

    @property
    def frame_size(self) -> tuple[int, int]:
        if self._cap is None:
            return (0, 0)
        w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return (w, h)

    @property
    def is_opened(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    @property
    def source_type(self) -> str:
        return "stream"


def create_video_source(source: str | int) -> VideoSource:
    """Factory function — সোর্স টাইপ অনুযায়ী সঠিক VideoSource তৈরি করো।

    Args:
        source: ফাইল path (str), webcam index (int/str), অথবা RTSP/HTTP URL (str)

    Returns:
        উপযুক্ত VideoSource instance
    """
    if isinstance(source, int):
        logger.info(f"Webcam source তৈরি হচ্ছে: index={source}")
        return WebcamSource(index=source)

    source_str = str(source).strip()

    if source_str.isdigit():
        logger.info(f"Webcam source তৈরি হচ্ছে: index={source_str}")
        return WebcamSource(index=int(source_str))

    if source_str.startswith("rtsp://") or source_str.startswith("rtmp://"):
        logger.info(f"RTSP CCTV source তৈরি হচ্ছে: {source_str[:50]}...")
        return RTSPSource(url=source_str)

    if source_str.startswith("http://") or source_str.startswith("https://"):
        logger.info(f"Mobile IP / HTTP Stream source তৈরি হচ্ছে: {source_str[:50]}...")
        return StreamSource(url=source_str)

    logger.info(f"MP4/File source তৈরি হচ্ছে: {source_str}")
    return MP4Source(path=source_str)
