
def read_moho_lipsync_data(f):
    """Read Moho format lipsync data from the given file object."""
    # Each line is in the format: <frame> <mouth shape>.
    # Mouth shape is a name from the Preston Blair set.
    # AI, E, O, U, WQ, L, FV, MBP, etc, rest.
    # The first line is a header and should be "MohoSwitch1".
    
    # Validate the header.
    header = f.readline().strip()
    if header != "MohoSwitch1":
        raise ValueError("Invalid Moho lip sync file header.")
    
    data = []

    for line_number, line in enumerate(f, start=2):
        
        line = line.strip()
        if not line:
            continue

        parts = line.split()

        if len(parts) != 2:
            raise ValueError(
                f"Invalid lip sync entry on line {line_number}."
            )

        try:
            frame_number = int(parts[0])
        except ValueError:
            raise ValueError(
                f"Invalid frame number on line {line_number}: {parts[0]}"
            ) from None

        mouth_shape = parts[1]
        data.append((frame_number, mouth_shape))

    if not data:
        raise ValueError("The lip sync file contains no animation data.")

    return data
