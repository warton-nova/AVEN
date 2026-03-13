import re

CONNECTORS = [
    " y ",
    " tambien ",
    " también ",
    " ademas ",
    " además ",
]


def split_message(message: str) -> list[str]:
    """
    Divide un mensaje en posibles intenciones.
    """

    if not message:
        return []

    text = message.lower()

    # separar por puntuación
    parts = re.split(r"[?.!]", text)

    results = []

    for part in parts:

        part = part.strip()

        if not part:
            continue

        connector_split = [part]

        for connector in CONNECTORS:

            new_parts = []

            for segment in connector_split:
                new_parts.extend(segment.split(connector))

            connector_split = new_parts

        for segment in connector_split:

            segment = segment.strip()

            if segment:
                results.append(segment)

    return results