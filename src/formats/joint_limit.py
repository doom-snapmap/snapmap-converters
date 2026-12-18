JOINT_ALIGNMENT = 8


# The stored count is one byte and includes padding to a complete group of eight.
MAX_PLAYBACK_JOINTS = (0xff // JOINT_ALIGNMENT) * JOINT_ALIGNMENT


def require_playback_joints(count, model):
    if count < 1:
        raise ValueError(f"{model} has no joints to animate.")
    if count > MAX_PLAYBACK_JOINTS:
        raise ValueError(f"{model} needs {count} joints in one playback role. "
                         f"The stock DOOM 2016 R1 decoder can animate {MAX_PLAYBACK_JOINTS} joints per role.")
