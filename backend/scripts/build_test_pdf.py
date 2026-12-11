"""Genera un PDF turistico real para probar la ruta de carga de archivos.

El PDF se construye a mano (objetos PDF + tabla xref) para no depender de
ninguna libreria que genere PDF, y para que la prueba sea reproducible en
cualquier maquina.

Uso:  python scripts/build_test_pdf.py [salida.pdf]
"""
from __future__ import annotations

import sys
from pathlib import Path

# Contenido de ejemplo: informacion turistica de Portoviejo.
LINEAS = [
    "Portoviejo, capital de Manabi",
    "",
    "Portoviejo es la capital de la provincia de Manabi, en la costa de",
    "Ecuador. Su centro historico se organiza alrededor de la plaza central,",
    "donde se encuentran la Catedral de Nuestra Senora de O y el Parque",
    "Central Eloy Alfaro.",
    "",
    "Museos y centros culturales",
    "",
    "El centro historico conserva la Casa de la Cultura, que expone piezas",
    "de la historia de la provincia, y el Museo de Arte Manuel de la Calle,",
    "con una pinacoteca dedicada a la pintura manabita.",
    "",
    "Gastronomia",
    "",
    "La cocina manabita es conocida en todo el pais. Los platos mas",
    "representativos son el viche (sopa de pescado con yuca), el encebollado",
    "de pescado, el corviche, la tonga de gallina y el bolon de verde. En la",
    "zona de Crucita, a pocos kilometros de la ciudad, se sirve pescado",
    "fresco a la parrilla frente al mar.",
    "",
    "Playas cercanas",
    "",
    "A diez minutos en vehiculo se encuentran las playas de San Jacinto y",
    "Crucita, con buen oleaje en temporada seca y numerosos talleres de",
    "artesanias de tagua y paja toquilla en los alrededores.",
]


def _objeto(numero: int, cuerpo: str) -> bytes:
    """Serializa un objeto PDF indirecto."""
    return f"{numero} 0 obj\n{cuerpo}\nendobj\n".encode("latin-1")


def construir_pdf(lineas: list[str]) -> bytes:
    """Construye un PDF de una pagina con el texto indicado."""
    # Flujo de contenido: una linea de texto por objeto BT/ET.
    ordenes = ["BT", "/F1 12 Tf", "72 720 Td"]
    for indice, linea in enumerate(lineas):
        if indice:
            ordenes.append("0 -16 Td")
        # Los parentesis son delimitadores de PDF: hay que escaparlos.
        escapada = linea.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        ordenes.append(f"({escapada}) Tj")
    ordenes.append("ET")
    flujo = "\n".join(ordenes).encode("latin-1")

    objetos: list[bytes] = [
        _objeto(1, "<< /Type /Catalog /Pages 2 0 R >>"),
        _objeto(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
        _objeto(
            3,
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        ),
        _objeto(4, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
        _objeto(5, f"<< /Length {len(flujo)} >>\nstream\n{flujo.decode('latin-1')}\nendstream"),
    ]

    # Tabla xref con los desplazamiento reales de cada objeto.
    pdf = bytearray(b"%PDF-1.4\n")
    desplazamientos: list[int] = []
    for cuerpo in objetos:
        desplazamientos.append(len(pdf))
        pdf += cuerpo

    inicio_xref = len(pdf)
    total = len(objetos) + 1

    pdf += f"xref\n0 {total}\n".encode("latin-1")
    pdf += b"0000000000 65535 f \n"
    for desplazamiento in desplazamientos:
        pdf += f"{desplazamiento:010d} 00000 n \n".encode("latin-1")

    pdf += (
        f"trailer\n<< /Size {total} /Root 1 0 R >>\nstartxref\n{inicio_xref}\n%%EOF\n"
    ).encode("latin-1")

    return bytes(pdf)


def main() -> int:
    destino = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent.parent / "sample_docs" / "portoviejo-turismo.pdf"
    )
    destino.parent.mkdir(parents=True, exist_ok=True)

    pdf = construir_pdf(LINEAS)
    destino.write_bytes(pdf)

    print(f"PDF generado: {destino}")
    print(f"Tamano: {len(pdf)} bytes")

    # Comprobacion: el PDF debe poder releerse con pypdf.
    from pypdf import PdfReader
    import io

    reader = PdfReader(io.BytesIO(pdf))
    texto = reader.pages[0].extract_text() or ""
    print(f"paginas: {len(reader.pages)}")
    print(f"caracteres extraidos: {len(texto)}")
    print("primera linea extraida:", texto.strip().splitlines()[0] if texto.strip() else "(vacio)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
