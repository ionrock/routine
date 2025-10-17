"""
Channel implementation for communication between routines
"""
import queue


class ChannelEmpty(Exception):
    """Raised when trying to receive from an empty channel (non-blocking)"""
    pass


class ChannelFull(Exception):
    """Raised when trying to send to a full channel (non-blocking)"""
    pass


class Channel:
    """
    A thread-safe channel for communication between routines.
    
    Similar to Go channels, provides send/receive operations for
    passing data between concurrent routines.
    
    Args:
        buffer: Maximum number of items that can be buffered.
                0 means unbuffered (send blocks until receive).
                None means unlimited buffer.
    """
    
    def __init__(self, buffer=0):
        """
        Create a new Channel.
        
        Args:
            buffer: Buffer size. 0 = unbuffered, None = unlimited, int = fixed size
        """
        if buffer is None:
            # Unlimited buffer
            self._queue = queue.Queue()
        else:
            # Fixed buffer (0 means unbuffered - sender blocks until receiver ready)
            self._queue = queue.Queue(maxsize=buffer)
    
    def send(self, value, timeout=None):
        """
        Send a value on the channel (blocking).
        
        Args:
            value: The value to send
            timeout: Maximum time to wait (None = wait forever)
        
        Raises:
            queue.Full: If timeout expires and channel is still full
        """
        self._queue.put(value, block=True, timeout=timeout)
    
    def send_nowait(self, value):
        """
        Send a value on the channel without blocking.
        
        Args:
            value: The value to send
        
        Raises:
            ChannelFull: If the channel is full
        """
        try:
            self._queue.put_nowait(value)
        except queue.Full:
            raise ChannelFull("Channel is full")
    
    def recv(self, timeout=None):
        """
        Receive a value from the channel (blocking).
        
        Args:
            timeout: Maximum time to wait (None = wait forever)
        
        Returns:
            The received value
        
        Raises:
            queue.Empty: If timeout expires and channel is still empty
        """
        return self._queue.get(block=True, timeout=timeout)
    
    def recv_nowait(self):
        """
        Receive a value from the channel without blocking.
        
        Returns:
            The received value
        
        Raises:
            ChannelEmpty: If the channel is empty
        """
        try:
            return self._queue.get_nowait()
        except queue.Empty:
            raise ChannelEmpty("Channel is empty")
    
    def __len__(self):
        """Return the number of items currently in the channel"""
        return self._queue.qsize()
