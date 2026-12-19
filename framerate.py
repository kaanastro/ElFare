"""Temporarily limit variable frame rate on UVC cameras that expose the control."""
import fcntl
import struct


class FramePriority:
    # Linux V4L2 single 8-byte control: V4L2_CID_EXPOSURE_AUTO_PRIORITY.
    GET, SET, PRIORITY = 0xC008561B, 0xC008561C, 0x009A0903

    def _priority(self, value=None):
        buf = bytearray(struct.pack("Ii", self.PRIORITY, value or 0))
        fcntl.ioctl(self.device, self.GET if value is None else self.SET, buf)
        return struct.unpack("Ii", buf)[1]

    def __init__(self, index):
        self.device = None
        self.fixed = False
        try:
            self.device = open(f"/dev/video{index}", "rb+", buffering=0)
            self.original = self._priority()
        except OSError:
            self.close()

    def set_fixed(self, fixed):
        if not self.device or self.fixed == fixed:
            return
        try:
            self._priority(0 if fixed else self.original)
            self.fixed = fixed
        except OSError:
            self.close()

    def close(self):
        if self.device:
            try:
                if self.fixed:
                    self._priority(self.original)
            except OSError:
                pass  # e.g. the USB camera was unplugged
            finally:
                self.device.close()
                self.device = None
