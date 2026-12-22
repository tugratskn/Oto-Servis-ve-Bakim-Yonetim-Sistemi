import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, url_for
from db import execute_query, fetch_all, fetch_one

parca_bp = Blueprint("parca", __name__, url_prefix="/parcalar")

KATEGORILER = [
    "Filtre",
    "Motor Yağı",
    "Fren Sistemi",
    "Elektrik & Akü",
    "Süspansiyon & Ön Takım",
    "Ateşleme",
    "Soğutma",
    "Diğer",
]


def _ondalik_cozumle(deger):
    return float((deger or "").strip().replace(",", "."))


@parca_bp.route("/")
def liste():
    q = request.args.get("q", "").strip()
    sadece_kritik = request.args.get("kritik", "").strip() == "1"

    kosullar = []
    parametreler = []

    if q:
        like_q = f"%{q}%"
        kosullar.append("(ParcaKodu LIKE ? OR ParcaAdi LIKE ? OR ISNULL(Kategori, '') LIKE ?)")
        parametreler.extend([like_q, like_q, like_q])

    if sadece_kritik:
        kosullar.append("StokAdedi <= KritikStokSeviyesi")

    where_sql = f"WHERE {' AND '.join(kosullar)}" if kosullar else ""

    parcalar = fetch_all(
        f"""
        SELECT ParcaID, ParcaKodu, ParcaAdi, Kategori, StokAdedi, KritikStokSeviyesi, BirimFiyat
        FROM YedekParcalar
        {where_sql}
        ORDER BY ParcaAdi ASC
        """,
        tuple(parametreler),
    )

    kritik_sayisi = fetch_one(
        "SELECT COUNT(*) AS Sayi FROM YedekParcalar WHERE StokAdedi <= KritikStokSeviyesi"
    )["Sayi"]

    return render_template(
        "parcalar.html",
        parcalar=parcalar,
        q=q,
        sadece_kritik=sadece_kritik,
        kritik_sayisi=kritik_sayisi,
    )


@parca_bp.route("/yeni", methods=["GET", "POST"])
def ekle():
    if request.method == "POST":
        parca_kodu = request.form.get("parca_kodu", "").strip().upper()
        parca_adi = request.form.get("parca_adi", "").strip()
        kategori = request.form.get("kategori", "").strip() or None
        stok_str = request.form.get("stok_adedi", "0").strip() or "0"
        kritik_str = request.form.get("kritik_stok", "5").strip() or "5"
        fiyat_str = request.form.get("birim_fiyat", "").strip()

        form_verisi = {
            "ParcaKodu": parca_kodu,
            "ParcaAdi": parca_adi,
            "Kategori": kategori or "",
            "StokAdedi": stok_str,
            "KritikStokSeviyesi": kritik_str,
            "BirimFiyat": fiyat_str,
        }

        if not (parca_kodu and parca_adi and fiyat_str):
            flash("Parça Kodu, Parça Adı ve Birim Fiyat zorunludur.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=False,
            )

        try:
            stok = int(stok_str)
            kritik = int(kritik_str)
            fiyat = _ondalik_cozumle(fiyat_str)
        except ValueError:
            flash("Stok, kritik seviye ve birim fiyat sayısal olmalıdır.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=False,
            )

        if stok < 0 or kritik < 0 or fiyat < 0:
            flash("Stok, kritik seviye ve fiyat 0'dan küçük olamaz.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=False,
            )

        try:
            execute_query(
                """
                INSERT INTO YedekParcalar
                    (ParcaKodu, ParcaAdi, Kategori, StokAdedi, KritikStokSeviyesi, BirimFiyat)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (parca_kodu, parca_adi, kategori, stok, kritik, fiyat),
            )
            flash(f"'{parca_adi}' ({parca_kodu}) stoğa eklendi.", "success")
            return redirect(url_for("parca.liste"))
        except pyodbc.IntegrityError:
            flash("Bu parça kodu sistemde zaten kayıtlı.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=False,
            )

    return render_template(
        "parca_form.html",
        parca=None,
        kategoriler=KATEGORILER,
        duzenleme=False,
    )


@parca_bp.route("/<int:parca_id>/duzenle", methods=["GET", "POST"])
def duzenle(parca_id):
    parca = fetch_one(
        """
        SELECT ParcaID, ParcaKodu, ParcaAdi, Kategori, StokAdedi, KritikStokSeviyesi, BirimFiyat
        FROM YedekParcalar
        WHERE ParcaID = ?
        """,
        (parca_id,),
    )
    if not parca:
        flash("Yedek parça bulunamadı.", "danger")
        return redirect(url_for("parca.liste"))

    if request.method == "POST":
        parca_kodu = request.form.get("parca_kodu", "").strip().upper()
        parca_adi = request.form.get("parca_adi", "").strip()
        kategori = request.form.get("kategori", "").strip() or None
        stok_str = request.form.get("stok_adedi", "0").strip() or "0"
        kritik_str = request.form.get("kritik_stok", "5").strip() or "5"
        fiyat_str = request.form.get("birim_fiyat", "").strip()

        form_verisi = {
            "ParcaID": parca_id,
            "ParcaKodu": parca_kodu,
            "ParcaAdi": parca_adi,
            "Kategori": kategori or "",
            "StokAdedi": stok_str,
            "KritikStokSeviyesi": kritik_str,
            "BirimFiyat": fiyat_str,
        }

        if not (parca_kodu and parca_adi and fiyat_str):
            flash("Parça Kodu, Parça Adı ve Birim Fiyat zorunludur.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=True,
            )

        try:
            stok = int(stok_str)
            kritik = int(kritik_str)
            fiyat = _ondalik_cozumle(fiyat_str)
        except ValueError:
            flash("Stok, kritik seviye ve birim fiyat sayısal olmalıdır.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=True,
            )

        if stok < 0 or kritik < 0 or fiyat < 0:
            flash("Stok, kritik seviye ve fiyat 0'dan küçük olamaz.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=True,
            )

        try:
            execute_query(
                """
                UPDATE YedekParcalar
                SET ParcaKodu = ?, ParcaAdi = ?, Kategori = ?,
                    StokAdedi = ?, KritikStokSeviyesi = ?, BirimFiyat = ?
                WHERE ParcaID = ?
                """,
                (parca_kodu, parca_adi, kategori, stok, kritik, fiyat, parca_id),
            )
            flash("Yedek parça bilgileri güncellendi.", "success")
            return redirect(url_for("parca.liste"))
        except pyodbc.IntegrityError:
            flash("Bu parça kodu başka bir parçada kayıtlı.", "danger")
            return render_template(
                "parca_form.html",
                parca=form_verisi,
                kategoriler=KATEGORILER,
                duzenleme=True,
            )

    return render_template(
        "parca_form.html",
        parca=parca,
        kategoriler=KATEGORILER,
        duzenleme=True,
    )


@parca_bp.route("/<int:parca_id>/stok-ekle", methods=["POST"])
def stok_ekle(parca_id):
    eklenecek_str = request.form.get("adet", "").strip()
    try:
        eklenecek = int(eklenecek_str)
    except ValueError:
        flash("Eklenecek adet tam sayı olmalıdır.", "danger")
        return redirect(url_for("parca.liste"))

    if eklenecek <= 0:
        flash("Eklenecek stok adedi 0'dan büyük olmalıdır.", "danger")
        return redirect(url_for("parca.liste"))

    execute_query(
        "UPDATE YedekParcalar SET StokAdedi = StokAdedi + ? WHERE ParcaID = ?",
        (eklenecek, parca_id),
    )
    flash(f"Stok +{eklenecek} adet artırıldı.", "success")
    return redirect(url_for("parca.liste"))


@parca_bp.route("/<int:parca_id>/sil", methods=["POST"])
def sil(parca_id):
    kullanim_sayisi = fetch_one(
        "SELECT COUNT(*) AS Sayi FROM KullanilanParcalar WHERE ParcaID = ?",
        (parca_id,),
    )["Sayi"]

    if kullanim_sayisi > 0:
        flash("Bu parça bir iş emrinde kullanıldığı için silinemez.", "warning")
        return redirect(url_for("parca.liste"))

    try:
        execute_query("DELETE FROM YedekParcalar WHERE ParcaID = ?", (parca_id,))
        flash("Yedek parça kaydı silindi.", "success")
    except pyodbc.IntegrityError:
        flash("İlişkili kayıtlar nedeniyle parça silinemedi.", "danger")

    return redirect(url_for("parca.liste"))