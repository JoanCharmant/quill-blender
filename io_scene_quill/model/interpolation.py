
# Quill interpolation model.

def ease(interpolation, u):
    """Remap the normalized time `u` according to the Quill interpolation mode."""
    if interpolation == "None":
        return 0.0
    elif interpolation == "EaseIn":
        return u * u * u
    elif interpolation == "EaseOut":
        return 1.0 - (1.0 - u) ** 3
    elif interpolation == "Smoothstep":
        return u * u * (3.0 - 2.0 * u)
    else:
        # Linear
        return u