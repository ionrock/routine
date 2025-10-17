"""
Tests for basic routine functionality
"""
import time
from routine import routine


def test_routine_spawns_and_executes():
    """Test that a routine can spawn and execute a simple function"""
    results = []
    
    def simple_task():
        results.append("executed")
    
    r = routine(simple_task)
    
    # Give the routine time to execute
    time.sleep(0.1)
    
    assert len(results) == 1
    assert results[0] == "executed"
    assert r is not None  # Should return a Routine object
