"""
Tests for Channel functionality
"""
import time
import threading
from routine import Channel, routine


def test_channel_creation():
    """Test that we can create a Channel"""
    ch = Channel()
    assert ch is not None


def test_channel_send_receive_same_thread():
    """Test basic send/receive using send_nowait and recv with timeout"""
    ch = Channel()
    
    # Send a value (non-blocking)
    ch.send_nowait("hello")
    
    # Receive the value with timeout (should get it immediately)
    value = ch.recv(timeout=1.0)
    assert value == "hello"


def test_channel_send_receive_across_threads():
    """Test send/receive across threads"""
    ch = Channel()
    received = []
    
    def receiver():
        value = ch.recv()
        received.append(value)
    
    # Start receiver thread
    t = threading.Thread(target=receiver)
    t.start()
    
    # Give receiver time to start waiting
    time.sleep(0.1)
    
    # Send value
    ch.send("cross-thread message")
    
    # Wait for receiver
    t.join(timeout=1.0)
    
    assert len(received) == 1
    assert received[0] == "cross-thread message"


def test_channel_with_routine():
    """Test channel communication with a routine"""
    ch = Channel()
    results = []
    
    def worker(input_ch):
        """Worker that receives values and processes them"""
        for _ in range(3):
            value = input_ch.recv()
            results.append(value * 2)
    
    # Start worker routine
    r = routine(worker, ch)
    
    # Send some values
    ch.send(1)
    ch.send(2)
    ch.send(3)
    
    # Wait for routine to complete
    r.result(timeout=2.0)
    
    assert results == [2, 4, 6]


def test_channel_done_pattern():
    """Test the Go-style 'done' channel pattern for cancellation"""
    done = Channel()
    iterations = []
    
    def worker(done_ch):
        """Worker that checks done channel and stops when signaled"""
        while True:
            try:
                # Non-blocking check of done channel
                done_ch.recv_nowait()
                return  # Got done signal, exit
            except:
                pass  # No done signal, continue working
            
            iterations.append(1)
            time.sleep(0.05)
            
            if len(iterations) >= 10:
                break  # Safety limit
    
    # Start worker
    r = routine(worker, done)
    
    # Let it run for a bit
    time.sleep(0.15)
    
    # Send done signal
    done.send(True)
    
    # Wait for completion
    r.result(timeout=1.0)
    
    # Should have done a few iterations but not all 10
    assert len(iterations) > 0
    assert len(iterations) < 10
