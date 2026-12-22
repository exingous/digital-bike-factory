"""What Python can call in the Rust code. Written by hand: keep it equal to src/python.rs."""

def minutes_for_job(base_minutes: float, speed: float) -> int:
    """Whole minutes for a job: base minutes / worker speed, rounded up (D-009).

    Raises ValueError if the minutes are not a whole number from 1 up, or if the speed is
    not above 0.
    """
