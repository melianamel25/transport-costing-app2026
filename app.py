import math
import sqlite3
from io import BytesIO
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "transport_costing.db"

st.set_page_config(
    page_title="Transportation Costing",
    page_icon="TC",
    layout="wide",
)

st.markdown(
    """
    <style>
    .quote-hero {
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        padding: 20px 22px;
        background: #ffffff;
        margin-bottom: 14px;
    }
    .quote-hero h2 {
        margin: 0;
        color: #111827;
        font-size: 1.6rem;
        letter-spacing: 0;
    }
    .quote-hero .muted {
        color: #6b7280;
        font-size: 0.92rem;
        margin-top: 4px;
    }
    .quote-pill {
        display: inline-block;
        border: 1px solid #d1d5db;
        border-radius: 999px;
        padding: 4px 10px;
        font-size: 0.82rem;
        color: #374151;
        margin-top: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


DEFAULT_ROUTES = pd.DataFrame(
    [
        ["RT-001", "Jakarta", "Bandung", 150, 3.5, "Baik", "Tol lancar, minim hambatan", "Gudang"],
        ["RT-002", "Jakarta", "Surabaya", 800, 14.0, "Sedang", "Macet di area Brebes saat peak season", "Gudang"],
        ["RT-003", "Jakarta", "Semarang", 450, 8.0, "Baik", "Mayoritas tol", "Gudang"],
        ["RT-004", "Surabaya", "Malang", 95, 2.5, "Sedang", "Jalan non-tol, rawan macet pasar", "Gudang"],
        ["RT-005", "Jakarta", "Merak", 120, 2.5, "Baik", "Akses pelabuhan, perlu jadwal ferry", "Pelabuhan"],
        ["RT-006", "Jakarta", "Pelabuhan Tanjung Priok", 35, 1.5, "Padat", "Antri di area pelabuhan saat jam sibuk", "Pelabuhan"],
        ["RT-007", "Surabaya", "Pelabuhan Tanjung Perak", 20, 1.0, "Padat", "Perlu jadwal slot bongkar muat", "Pelabuhan"],
        ["RT-008", "Bandung", "Pelabuhan Tanjung Priok", 180, 4.0, "Sedang", "Lewat tol Cipularang, rawan macet weekend", "Pelabuhan"],
        ["RT-009", "Semarang", "Pelabuhan Tanjung Emas", 12, 0.75, "Padat", "Akses langsung area pelabuhan", "Pelabuhan"],
        ["RT-010", "Jakarta", "Cikarang", 55, 1.5, "Baik", "Kawasan industri, banyak titik drop", "Gudang"],
    ],
    columns=[
        "rute_id",
        "asal",
        "tujuan",
        "jarak_km",
        "estimasi_jam",
        "kondisi_jalan",
        "catatan",
        "tipe_tujuan",
    ],
)

DEFAULT_VEHICLES = pd.DataFrame(
    [
        ["VH-001", "Engkel (CDD)", 3, 9.0, 1.0, 150_000],
        ["VH-002", "Fuso (CDD Besar)", 8, 6.0, 1.2, 175_000],
        ["VH-003", "Tronton", 15, 4.0, 1.5, 200_000],
        ["VH-004", "Trailer 20ft", 20, 3.0, 2.0, 250_000],
        ["VH-005", "Trailer 40ft", 30, 2.5, 2.5, 275_000],
        ["VH-006", "Trailer 20ft Container", 20, 3.0, 2.0, 250_000],
        ["VH-007", "Trailer 40ft Container", 30, 2.5, 2.5, 275_000],
        ["VH-008", "Flatbed Pelabuhan", 25, 2.8, 2.2, 260_000],
    ],
    columns=[
        "kendaraan_id",
        "jenis_kendaraan",
        "kapasitas_ton",
        "konsumsi_km_liter",
        "biaya_tol_multiplier",
        "driver_allowance_hari",
    ],
)

DEFAULT_TARIFFS = pd.DataFrame(
    [
        ["RT-001", 6_800, 150_000, 0, 50_000, "Internal, Jun-2026", 0],
        ["RT-002", 6_800, 450_000, 0, 150_000, "Internal, Jun-2026", 0],
        ["RT-003", 6_800, 280_000, 0, 100_000, "Internal, Jun-2026", 0],
        ["RT-004", 6_800, 0, 0, 75_000, "Internal, Jun-2026", 0],
        ["RT-005", 6_800, 80_000, 350_000, 60_000, "Internal, Jun-2026", 350_000],
        ["RT-006", 6_800, 25_000, 0, 50_000, "Internal, Jun-2026", 450_000],
        ["RT-007", 6_800, 15_000, 0, 50_000, "Internal, Jun-2026", 400_000],
        ["RT-008", 6_800, 220_000, 0, 75_000, "Internal, Jun-2026", 450_000],
        ["RT-009", 6_800, 0, 0, 40_000, "Internal, Jun-2026", 380_000],
        ["RT-010", 6_800, 50_000, 0, 30_000, "Internal, Jun-2026", 0],
    ],
    columns=[
        "rute_id",
        "harga_bbm_liter",
        "total_tarif_tol",
        "tarif_ferry",
        "biaya_pendukung_lain",
        "sumber_update",
        "biaya_handling_pelabuhan",
    ],
)

TABLES = {
    "routes": DEFAULT_ROUTES,
    "vehicles": DEFAULT_VEHICLES,
    "tariffs": DEFAULT_TARIFFS,
}

NUMERIC_COLUMNS = {
    "routes": ["jarak_km", "estimasi_jam"],
    "vehicles": [
        "kapasitas_ton",
        "konsumsi_km_liter",
        "biaya_tol_multiplier",
        "driver_allowance_hari",
    ],
    "tariffs": [
        "harga_bbm_liter",
        "total_tarif_tol",
        "tarif_ferry",
        "biaya_pendukung_lain",
        "biaya_handling_pelabuhan",
    ],
}


def get_connection() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def init_database() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS routes (
                rute_id TEXT PRIMARY KEY,
                asal TEXT NOT NULL,
                tujuan TEXT NOT NULL,
                jarak_km REAL NOT NULL,
                estimasi_jam REAL NOT NULL,
                kondisi_jalan TEXT NOT NULL,
                catatan TEXT NOT NULL,
                tipe_tujuan TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vehicles (
                kendaraan_id TEXT PRIMARY KEY,
                jenis_kendaraan TEXT NOT NULL UNIQUE,
                kapasitas_ton REAL NOT NULL,
                konsumsi_km_liter REAL NOT NULL,
                biaya_tol_multiplier REAL NOT NULL,
                driver_allowance_hari REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tariffs (
                rute_id TEXT PRIMARY KEY,
                harga_bbm_liter REAL NOT NULL,
                total_tarif_tol REAL NOT NULL,
                tarif_ferry REAL NOT NULL,
                biaya_pendukung_lain REAL NOT NULL,
                sumber_update TEXT NOT NULL,
                biaya_handling_pelabuhan REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS quotation_history (
                quote_no TEXT PRIMARY KEY,
                saved_at TEXT NOT NULL,
                quote_date TEXT NOT NULL,
                valid_until TEXT NOT NULL,
                customer TEXT NOT NULL,
                pic TEXT NOT NULL,
                route TEXT NOT NULL,
                vehicle TEXT NOT NULL,
                qty INTEGER NOT NULL,
                subtotal REAL NOT NULL,
                ppn REAL NOT NULL,
                total_invoice REAL NOT NULL,
                pdf_blob BLOB NOT NULL
            )
            """
        )

        for table_name, default_df in TABLES.items():
            count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            if count == 0:
                default_df.to_sql(table_name, conn, if_exists="append", index=False)


def load_table(table_name: str) -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)


def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return load_table("routes"), load_table("vehicles"), load_table("tariffs")


def load_quotation_history() -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql_query(
            """
            SELECT
                quote_no,
                saved_at,
                quote_date,
                valid_until,
                customer,
                pic,
                route,
                vehicle,
                qty,
                subtotal,
                ppn,
                total_invoice
            FROM quotation_history
            ORDER BY saved_at DESC
            """,
            conn,
        )


def get_quotation_pdf(quote_no: str) -> bytes | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT pdf_blob FROM quotation_history WHERE quote_no = ?",
            (quote_no,),
        ).fetchone()
    return row[0] if row else None


def clean_editor_data(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    clean_df = df.copy()
    clean_df = clean_df.dropna(how="all")
    clean_df = clean_df.fillna("")

    for column in NUMERIC_COLUMNS[table_name]:
        clean_df[column] = pd.to_numeric(clean_df[column], errors="coerce").fillna(0)

    text_columns = [column for column in clean_df.columns if column not in NUMERIC_COLUMNS[table_name]]
    for column in text_columns:
        clean_df[column] = clean_df[column].astype(str).str.strip()

    return clean_df


def validate_data(routes: pd.DataFrame, vehicles: pd.DataFrame, tariffs: pd.DataFrame) -> list[str]:
    errors = []

    if routes["rute_id"].eq("").any():
        errors.append("Master Rute: rute_id tidak boleh kosong.")
    if vehicles["kendaraan_id"].eq("").any():
        errors.append("Master Kendaraan: kendaraan_id tidak boleh kosong.")
    if vehicles["jenis_kendaraan"].eq("").any():
        errors.append("Master Kendaraan: jenis_kendaraan tidak boleh kosong.")
    if tariffs["rute_id"].eq("").any():
        errors.append("Tarif: rute_id tidak boleh kosong.")

    if routes["rute_id"].duplicated().any():
        errors.append("Master Rute: rute_id harus unik.")
    if vehicles["kendaraan_id"].duplicated().any():
        errors.append("Master Kendaraan: kendaraan_id harus unik.")
    if vehicles["jenis_kendaraan"].duplicated().any():
        errors.append("Master Kendaraan: jenis_kendaraan harus unik.")
    if tariffs["rute_id"].duplicated().any():
        errors.append("Tarif: rute_id harus unik.")

    unknown_tariffs = sorted(set(tariffs["rute_id"]) - set(routes["rute_id"]))
    if unknown_tariffs:
        errors.append(f"Tarif: rute_id belum ada di Master Rute: {', '.join(unknown_tariffs)}.")

    missing_tariffs = sorted(set(routes["rute_id"]) - set(tariffs["rute_id"]))
    if missing_tariffs:
        errors.append(f"Tarif: belum ada tarif untuk rute: {', '.join(missing_tariffs)}.")

    if (routes["jarak_km"] <= 0).any():
        errors.append("Master Rute: jarak_km harus lebih dari 0.")
    if (routes["estimasi_jam"] <= 0).any():
        errors.append("Master Rute: estimasi_jam harus lebih dari 0.")
    if (vehicles["konsumsi_km_liter"] <= 0).any():
        errors.append("Master Kendaraan: konsumsi_km_liter harus lebih dari 0.")

    return errors


def save_all_data(routes: pd.DataFrame, vehicles: pd.DataFrame, tariffs: pd.DataFrame) -> None:
    with get_connection() as conn:
        routes.to_sql("routes", conn, if_exists="replace", index=False)
        vehicles.to_sql("vehicles", conn, if_exists="replace", index=False)
        tariffs.to_sql("tariffs", conn, if_exists="replace", index=False)


def reset_database() -> None:
    with get_connection() as conn:
        for table_name, default_df in TABLES.items():
            default_df.to_sql(table_name, conn, if_exists="replace", index=False)


def save_quotation_history(
    quote_no: str,
    quote_date: date,
    valid_until: date,
    customer: str,
    pic: str,
    result: dict,
    qty: int,
    subtotal: float,
    ppn: float,
    total_invoice: float,
    pdf_blob: bytes,
) -> None:
    saved_at = date.today().isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO quotation_history (
                quote_no,
                saved_at,
                quote_date,
                valid_until,
                customer,
                pic,
                route,
                vehicle,
                qty,
                subtotal,
                ppn,
                total_invoice,
                pdf_blob
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                quote_no,
                saved_at,
                quote_date.isoformat(),
                valid_until.isoformat(),
                customer,
                pic,
                result["Rute"],
                result["Jenis Kendaraan"],
                qty,
                subtotal,
                ppn,
                total_invoice,
                pdf_blob,
            ),
        )


def rupiah(value: float) -> str:
    return f"Rp {value:,.0f}".replace(",", ".")


def build_quotation_pdf(
    quote_no: str,
    quote_date: date,
    valid_until: date,
    customer: str,
    pic: str,
    result: dict,
    qty: int,
    subtotal: float,
    ppn: float,
    total_invoice: float,
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("<b>PT GRAHAPRIMA SUKSESMANDIRI</b>", styles["Title"]))
    story.append(Paragraph("Transportation & Logistics Services", styles["Normal"]))
    story.append(Spacer(1, 18))
    story.append(Paragraph("<b>QUOTATION</b>", styles["Heading1"]))

    meta_table = Table(
        [
            ["No. Quotation", quote_no],
            ["Tanggal", quote_date.strftime("%d %B %Y")],
            ["Berlaku hingga", valid_until.strftime("%d %B %Y")],
            ["Kepada", customer],
            ["PIC", pic],
        ],
        colWidths=[120, 360],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 18))

    detail_table = Table(
        [
            ["Rute", result["Rute"]],
            ["Jenis Kendaraan", result["Jenis Kendaraan"]],
            ["Estimasi Jarak", f"{result['Jarak (km)']} km"],
        ],
        colWidths=[120, 360],
    )
    detail_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(Paragraph("<b>Detail Pengiriman</b>", styles["Heading2"]))
    story.append(detail_table)
    story.append(Spacer(1, 18))

    line_table = Table(
        [
            ["No.", "Deskripsi Layanan", "Qty", "Jumlah"],
            [
                "1",
                "Jasa Transportasi & Pengiriman",
                str(qty),
                rupiah(subtotal),
            ],
            ["", "PPN 11%", "", rupiah(ppn)],
            ["", "TOTAL TAGIHAN", "", rupiah(total_invoice)],
        ],
        colWidths=[36, 286, 54, 104],
    )
    line_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (1, -1), (-1, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(line_table)
    story.append(Spacer(1, 18))

    terms = [
        "Harga sudah termasuk BBM, tol, dan biaya pendukung sesuai rute di atas.",
        "Pembayaran 50% di muka, 50% setelah barang diterima.",
        "Quotation berlaku sesuai tanggal yang tercantum di atas.",
        "Perubahan rute/kondisi lapangan dapat mempengaruhi penyesuaian harga.",
    ]
    story.append(Paragraph("<b>Syarat & Ketentuan</b>", styles["Heading2"]))
    for index, term in enumerate(terms, start=1):
        story.append(Paragraph(f"{index}. {term}", styles["Normal"]))

    story.append(Spacer(1, 36))
    signature_table = Table(
        [
            ["Hormat kami,", "Disetujui oleh,"],
            ["", ""],
            ["(_____________________)", "(_____________________)"],
            ["Marketing/Costing Team", "Customer"],
        ],
        colWidths=[240, 240],
        rowHeights=[20, 50, 20, 20],
    )
    signature_table.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    story.append(signature_table)

    doc.build(story)
    return buffer.getvalue()


def calculate_cost(
    route_id: str,
    vehicle_name: str,
    margin_percent: float,
    routes: pd.DataFrame,
    vehicles: pd.DataFrame,
    tariffs: pd.DataFrame,
) -> dict:
    route = routes.loc[routes["rute_id"] == route_id].iloc[0]
    vehicle = vehicles.loc[vehicles["jenis_kendaraan"] == vehicle_name].iloc[0]
    tariff = tariffs.loc[tariffs["rute_id"] == route_id].iloc[0]

    fuel_liters = route["jarak_km"] / vehicle["konsumsi_km_liter"]
    fuel_cost = fuel_liters * tariff["harga_bbm_liter"]
    toll_cost = tariff["total_tarif_tol"] * vehicle["biaya_tol_multiplier"]
    ferry_other_cost = tariff["tarif_ferry"] + tariff["biaya_pendukung_lain"]
    port_handling_cost = (
        tariff["biaya_handling_pelabuhan"]
        if route["tipe_tujuan"] == "Pelabuhan"
        else 0
    )
    driver_days = math.ceil(route["estimasi_jam"] / 10)
    driver_allowance = driver_days * vehicle["driver_allowance_hari"]
    total_cost = fuel_cost + toll_cost + ferry_other_cost + port_handling_cost + driver_allowance
    margin = margin_percent / 100
    sell_rate = total_cost / (1 - margin) if margin < 1 else 0
    margin_amount = sell_rate - total_cost

    return {
        "Rute": f"{route['asal']} - {route['tujuan']}",
        "Jenis Kendaraan": vehicle["jenis_kendaraan"],
        "Jarak (km)": route["jarak_km"],
        "Estimasi Waktu (jam)": route["estimasi_jam"],
        "Kondisi Jalan": route["kondisi_jalan"],
        "Tipe Tujuan": route["tipe_tujuan"],
        "Konsumsi BBM (liter)": fuel_liters,
        "Biaya BBM": fuel_cost,
        "Biaya Tol": toll_cost,
        "Biaya Ferry + Lain": ferry_other_cost,
        "Biaya Handling Pelabuhan": port_handling_cost,
        "Driver Allowance": driver_allowance,
        "Total Cost Operasional": total_cost,
        "Margin Target (%)": margin_percent,
        "Rate Jual ke Customer": sell_rate,
        "Margin": margin_amount,
        "Catatan": route["catatan"],
        "Sumber Tarif": tariff["sumber_update"],
    }


def editable_table(title: str, table_name: str, df: pd.DataFrame) -> pd.DataFrame:
    st.subheader(title)
    return st.data_editor(
        df,
        hide_index=True,
        num_rows="dynamic",
        use_container_width=True,
        key=f"editor_{table_name}",
    )


init_database()
ROUTES, VEHICLES, TARIFFS = load_data()

st.title("Transportation Costing Calculator")

tab_costing, tab_quotation, tab_history, tab_master = st.tabs(
    ["Costing", "Quotation", "History", "Master Data"]
)

has_complete_data = not ROUTES.empty and not VEHICLES.empty and not TARIFFS.empty

with tab_costing:
    if not has_complete_data:
        st.warning("Master data belum lengkap. Lengkapi dulu data rute, kendaraan, dan tarif.")
    else:
        left, right = st.columns([0.34, 0.66], gap="large")

        route_labels = {
            row.rute_id: f"{row.rute_id} | {row.asal} - {row.tujuan}"
            for row in ROUTES.itertuples()
        }

        with left:
            route_id = st.selectbox(
                "Rute",
                ROUTES["rute_id"].tolist(),
                format_func=lambda item: route_labels[item],
            )
            vehicle_name = st.selectbox("Jenis Kendaraan", VEHICLES["jenis_kendaraan"].tolist())
            margin_percent = st.slider("Margin Target", 0.0, 50.0, 15.0, 0.5, format="%.1f%%")
            qty = st.number_input("Jumlah rit", min_value=1, value=1, step=1)

        result = calculate_cost(route_id, vehicle_name, margin_percent, ROUTES, VEHICLES, TARIFFS)
        total_cost = result["Total Cost Operasional"] * qty
        sell_rate = result["Rate Jual ke Customer"] * qty
        margin_amount = result["Margin"] * qty

        with right:
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Cost", rupiah(total_cost))
            m2.metric("Rate Jual", rupiah(sell_rate))
            m3.metric("Margin", rupiah(margin_amount))

            breakdown = pd.DataFrame(
                [
                    ["Biaya BBM", result["Biaya BBM"] * qty],
                    ["Biaya Tol", result["Biaya Tol"] * qty],
                    ["Biaya Ferry + Lain", result["Biaya Ferry + Lain"] * qty],
                    ["Handling Pelabuhan", result["Biaya Handling Pelabuhan"] * qty],
                    ["Driver Allowance", result["Driver Allowance"] * qty],
                ],
                columns=["Komponen", "Nilai"],
            )
            breakdown["Nilai"] = breakdown["Nilai"].map(rupiah)
            st.dataframe(breakdown, hide_index=True, use_container_width=True)

            detail = pd.DataFrame(
                [
                    ["Rute", result["Rute"]],
                    ["Jarak", f"{result['Jarak (km)']} km"],
                    ["Estimasi Waktu", f"{result['Estimasi Waktu (jam)']} jam"],
                    ["Kondisi Jalan", result["Kondisi Jalan"]],
                    ["Tipe Tujuan", result["Tipe Tujuan"]],
                    ["Konsumsi BBM", f"{result['Konsumsi BBM (liter)']:.2f} liter"],
                    ["Sumber Tarif", result["Sumber Tarif"]],
                    ["Catatan", result["Catatan"]],
                ],
                columns=["Info", "Nilai"],
            )
            st.dataframe(detail, hide_index=True, use_container_width=True)

with tab_quotation:
    if not has_complete_data:
        st.warning("Master data belum lengkap. Lengkapi dulu data rute, kendaraan, dan tarif.")
    else:
        form_left, form_right = st.columns([0.38, 0.62], gap="large")
        with form_left:
            quote_no = st.text_input("No. Quotation", f"QT/{date.today():%Y%m}/001")
            customer = st.text_input("Customer", "PT ABC")
            pic = st.text_input("PIC", "Ria")
        quote_date = date.today()
        valid_until = date.today() + timedelta(days=14)

        result = calculate_cost(route_id, vehicle_name, margin_percent, ROUTES, VEHICLES, TARIFFS)
        subtotal = result["Rate Jual ke Customer"] * qty
        ppn = subtotal * 0.11
        total_invoice = subtotal + ppn
        pdf_bytes = build_quotation_pdf(
            quote_no,
            quote_date,
            valid_until,
            customer,
            pic,
            result,
            qty,
            subtotal,
            ppn,
            total_invoice,
        )

        with form_right:
            st.markdown(
                f"""
                <div class="quote-hero">
                    <h2>{customer}</h2>
                    <div class="muted">{quote_no} | Berlaku hingga {valid_until:%d %B %Y}</div>
                    <span class="quote-pill">{result["Rute"]}</span>
                    <span class="quote-pill">{result["Jenis Kendaraan"]}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            total_col, ppn_col, grand_col = st.columns(3)
            total_col.metric("Subtotal", rupiah(subtotal))
            ppn_col.metric("PPN 11%", rupiah(ppn))
            grand_col.metric("Total Tagihan", rupiah(total_invoice))

        quote = pd.DataFrame(
            [
                ["Jasa Transportasi & Pengiriman", result["Rute"], str(qty), rupiah(subtotal)],
                ["PPN 11%", "", "", rupiah(ppn)],
                ["Total Tagihan", "", "", rupiah(total_invoice)],
            ],
            columns=["Deskripsi", "Rute", "Qty", "Jumlah"],
        )

        st.subheader("Preview Quotation")
        st.dataframe(quote, hide_index=True, use_container_width=True)

        action_pdf, action_save = st.columns([0.35, 0.65])
        with action_pdf:
            st.download_button(
                "Download Quotation PDF",
                pdf_bytes,
                file_name=f"{quote_no.replace('/', '-')}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        with action_save:
            save_quote_clicked = st.button(
                "Simpan ke History",
                type="primary",
                use_container_width=True,
            )

        if save_quote_clicked:
            if not quote_no.strip() or not customer.strip():
                st.error("No. quotation dan customer wajib diisi.")
            else:
                save_quotation_history(
                    quote_no.strip(),
                    quote_date,
                    valid_until,
                    customer.strip(),
                    pic.strip(),
                    result,
                    qty,
                    subtotal,
                    ppn,
                    total_invoice,
                    pdf_bytes,
                )
                st.success("Quotation tersimpan ke history.")

with tab_history:
    history = load_quotation_history()
    st.subheader("History Quotation")

    if history.empty:
        st.info("Belum ada quotation yang disimpan.")
    else:
        display_history = history.copy()
        for money_column in ["subtotal", "ppn", "total_invoice"]:
            display_history[money_column] = display_history[money_column].map(rupiah)

        st.dataframe(
            display_history.rename(
                columns={
                    "quote_no": "No. Quotation",
                    "saved_at": "Tanggal Simpan",
                    "quote_date": "Tanggal",
                    "valid_until": "Berlaku Hingga",
                    "customer": "Customer",
                    "pic": "PIC",
                    "route": "Rute",
                    "vehicle": "Kendaraan",
                    "qty": "Qty",
                    "subtotal": "Subtotal",
                    "ppn": "PPN",
                    "total_invoice": "Total",
                }
            ),
            hide_index=True,
            use_container_width=True,
        )

        selected_quote = st.selectbox(
            "Pilih quotation",
            history["quote_no"].tolist(),
            format_func=lambda item: f"{item} | {history.loc[history['quote_no'] == item, 'customer'].iloc[0]}",
        )
        selected_pdf = get_quotation_pdf(selected_quote)

        if selected_pdf:
            st.download_button(
                "Download PDF dari History",
                selected_pdf,
                file_name=f"{selected_quote.replace('/', '-')}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )

with tab_master:
    st.caption(f"Database aktif: {DB_PATH}")

    edited_routes = editable_table("Master Rute", "routes", ROUTES)
    edited_vehicles = editable_table("Master Kendaraan", "vehicles", VEHICLES)
    edited_tariffs = editable_table("Tarif BBM, Tol, Ferry", "tariffs", TARIFFS)

    save_col, reset_col = st.columns([0.2, 0.8])
    with save_col:
        save_clicked = st.button("Simpan Database", type="primary", use_container_width=True)
    with reset_col:
        reset_clicked = st.button("Reset ke Data Awal", use_container_width=True)

    if save_clicked:
        clean_routes = clean_editor_data(edited_routes, "routes")
        clean_vehicles = clean_editor_data(edited_vehicles, "vehicles")
        clean_tariffs = clean_editor_data(edited_tariffs, "tariffs")
        errors = validate_data(clean_routes, clean_vehicles, clean_tariffs)

        if errors:
            for error in errors:
                st.error(error)
        else:
            save_all_data(clean_routes, clean_vehicles, clean_tariffs)
            st.success("Database berhasil disimpan. Kalkulator sudah memakai data terbaru.")
            st.rerun()

    if reset_clicked:
        reset_database()
        st.success("Database berhasil dikembalikan ke data awal.")
        st.rerun()
