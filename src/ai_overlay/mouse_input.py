"""Dieu khien bang chuot.

    Giu nut MOUSE_HOLD_TIME giay   -> chup + hoi
    Bam MOUSE_CLICKS_TOGGLE cai    -> an/hien
    1 hoac 2 cai                   -> KHONG lam gi

VI SAO DEM LUC NHA, KHONG PHAI LUC NHAN:

1. Giu lau roi nha cung la mot cu click. Neu dem luc nhan thi mot lan giu lau
   da cong vao bo dem roi, lan sau bam them 2 cai nua la thanh 3 -> an/hien
   ngoai y muon. Dem luc nha thi bo qua duoc cu nha cua lan giu lau.

2. Windows khong gui WM_LBUTTONDOWN hai lan khi double click: cu nhan thu 2
   den duoi dang WM_LBUTTONDBLCLK (thu vien mouse dich thanh "double").
   Nhung luc NHA thi khong co bien the nao - moi lan nha deu la "up".
   Nen dem luc nha thi khong con phai lo chuyen down/double nua.

VI SAO PHAI CHO HET GIO MOI QUYET DINH SO CLICK:
Bam 3 cai thi sau cai thu 2 chua the ket luan gi. Moi cu click huy gio cu va
hen lai; het gio khong thay click nua moi nhin bo dem. Nghia la hanh dong
luon cham hon cu click cuoi dung bang MOUSE_CLICK_GAP giay.

ClickCounter khong dinh gi toi thu vien mouse nen test duoc bang moc gio gia.
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Callable

from . import config

try:
    import mouse
except ImportError:          # chua cai: tinh nang chuot se tu tat
    mouse = None


class ClickCounter:
    """Dem so cu click lien tiep roi bao ket qua khi cum click ket thuc."""

    def __init__(self, gap: float, on_result: Callable[[int], None]):
        self.gap = gap
        self.on_result = on_result
        self._count = 0
        self._last = 0.0
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def click(self, now: float | None = None) -> None:
        """Goi moi khi co mot cu click hoan chinh. `now` chi dung cho test."""
        if now is None:
            now = time.monotonic()
        with self._lock:
            # Cach cu click truoc qua lau -> day la cum moi, dem lai tu 1.
            if now - self._last > self.gap:
                self._count = 1
            else:
                self._count += 1
            self._last = now

            if self._timer is not None:
                self._timer.cancel()
            dem = self._count
            self._timer = threading.Timer(self.gap, self.on_result, args=(dem,))
            self._timer.daemon = True
            self._timer.start()

    def stop(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None


class MouseWatcher:
    """Noi thu vien mouse voi hanh dong cua app."""

    def __init__(self, on_clicks: Callable[[], None], on_hold: Callable[[], None]):
        self.on_clicks = on_clicks          # du so click -> an/hien
        self.on_hold = on_hold              # giu du lau   -> chup + hoi
        self.counter = ClickCounter(config.MOUSE_CLICK_GAP, self._du_click)
        self._hold_timer: threading.Timer | None = None
        self._da_giu_lau = False
        self._lock = threading.Lock()
        self._hooked = False

    # ------------------------------------------------------------- su kien
    def _nhan(self) -> None:
        """Nut vua duoc nhan xuong: bat dau dem gio giu."""
        with self._lock:
            self._da_giu_lau = False
            if self._hold_timer is not None:
                self._hold_timer.cancel()
            self._hold_timer = threading.Timer(config.MOUSE_HOLD_TIME, self._giu_du_lau)
            self._hold_timer.daemon = True
            self._hold_timer.start()

    def _giu_du_lau(self) -> None:
        """Het gio ma nut van chua nha -> kich hoat, va danh dau de bo qua cu nha."""
        with self._lock:
            self._da_giu_lau = True
            self._hold_timer = None
        self.on_hold()

    def _nha(self) -> None:
        """Nut vua duoc nha: huy gio giu, roi tinh click neu chua kich hoat."""
        with self._lock:
            if self._hold_timer is not None:
                self._hold_timer.cancel()
                self._hold_timer = None
            bo_qua = self._da_giu_lau
            self._da_giu_lau = False
        if not bo_qua:
            self.counter.click()

    def _du_click(self, dem: int) -> None:
        if dem >= config.MOUSE_CLICKS_TOGGLE:
            self.on_clicks()

    # ------------------------------------------------------------- gan/go
    def start(self) -> bool:
        """Gan hook. Tra ve True neu gan duoc."""
        if not config.MOUSE_FEATURE:
            return False
        if mouse is None:
            print("Tinh nang chuot can thu vien 'mouse'. Chay: pip install mouse",
                  file=sys.stderr)
            return False
        try:
            nut = (config.MOUSE_BUTTON,)
            # "double" la cu nhan thu 2 cua mot double click - van la mot lan nhan.
            mouse.on_button(self._nhan, buttons=nut, types=("down", "double"))
            mouse.on_button(self._nha, buttons=nut, types=("up",))
            self._hooked = True
            return True
        except Exception as exc:
            print(f"Khong gan duoc hook chuot: {exc}", file=sys.stderr)
            return False

    def stop(self) -> None:
        self.counter.stop()
        with self._lock:
            if self._hold_timer is not None:
                self._hold_timer.cancel()
                self._hold_timer = None
        if self._hooked and mouse is not None:
            try:
                mouse.unhook_all()
            except Exception:
                pass
            self._hooked = False
