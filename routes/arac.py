import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, url_for
from db import execute_query, fetch_all, fetch_one

arac_bp = Blueprint("arac", __name__, url_prefix="/araclar")

YAKIT_TIPLERI = ["Benzin", "Dizel", "LPG", "Hibrit", "Elektrik"]


def _musterileri_getir():
    return fetch_all(
        "SELECT MusteriID, AdSoyad, Telefon FROM Musteriler ORDER BY AdSoyad ASC"
    )


@arac_bp.route("/")
def liste():
    q = request.args.get("q", "").strip()
    musteri_id = request.args.get("musteri_id", "").strip()

    kosullar = []
    parametreler = []

    if q:
        like_q = f"%{q}%"
        kosullar.append(
            "(a.Plaka LIKE ? OR a.Marka LIKE ? OR a.Model LIKE ? OR m.AdSoyad LIKE ? OR ISNULL(a.SasiNo, '') LIKE ?)"
        )
        parametreler.extend([like_q, like_q, like_q, like_q, like_q])

    if musteri_id.isdigit():
        kosullar.append("a.MusteriID = ?")
        parametreler.append(int(musteri_id))

    where_sql = f"WHERE {' AND '.join(kosullar)}" if kosullar else ""

    araclar = fetch_all(
        f"""
        SELECT
            a.AracID,
            a.MusteriID,
            a.Plaka,
            a.Marka,
            a.Model,
            a.ModelYili,
            a.SasiNo,
            a.Kilometre,
            a.YakitTipi,
            m.AdSoyad AS MusteriAdi,
            m.Telefon AS MusteriTelefon
        FROM Araclar a
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        {where_sql}
        ORDER BY a.AracID DESC
        """,
        tuple(parametreler),
    )

    secili_musteri = None
    if musteri_id.isdigit():
        secili_musteri = fetch_one(
            "SELECT MusteriID, AdSoyad FROM Musteriler WHERE MusteriID = ?",
            (int(musteri_id),),
        )

    return render_template(
        "araclar.html",
        araclar=araclar,
        q=q,
        secili_musteri=secili_musteri,
    )


@arac_bp.route("/yeni", methods=["GET", "POST"])
def ekle():
    musteriler = _musterileri_getir()
    on_secili_musteri = request.args.get("musteri_id", "").strip()
    varsayilan_arac = (
        {"MusteriID": int(on_secili_musteri)} if on_secili_musteri.isdigit() else None
    )

    if request.method == "POST":
        musteri_id = request.form.get("musteri_id", "").strip()
        plaka = request.form.get("plaka", "").strip().upper()
        marka = request.form.get("marka", "").strip()
        model = request.form.get("model", "").strip()
        model_yili_str = request.form.get("model_yili", "").strip()
        sasi_no = request.form.get("sasi_no", "").strip().upper() or None
        kilometre_str = request.form.get("kilometre", "0").strip() or "0"
        yakit_tipi = request.form.get("yakit_tipi", "").strip() or None

        form_verisi = {
            "MusteriID": int(musteri_id) if musteri_id.isdigit() else None,
            "Plaka": plaka,
            "Marka": marka,
            "Model": model,
            "ModelYili": model_yili_str,
            "SasiNo": sasi_no or "",
            "Kilometre": kilometre_str,
            "YakitTipi": yakit_tipi or "",
        }

        if not (musteri_id.isdigit() and plaka and marka and model and model_yili_str):
            flash("Müşteri, Plaka, Marka, Model ve Model Yılı alanları zorunludur.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=False,
            )

        try:
            model_yili = int(model_yili_str)
            kilometre = int(kilometre_str)
        except ValueError:
            flash("Model yılı ve kilometre sayısal olmalıdır.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=False,
            )

        if not (1950 <= model_yili <= 2030):
            flash("Model yılı 1950 ile 2030 arasında olmalıdır.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=False,
            )

        if kilometre < 0:
            flash("Kilometre 0'dan küçük olamaz.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=False,
            )

        try:
            execute_query(
                """
                INSERT INTO Araclar (MusteriID, Plaka, Marka, Model, ModelYili, SasiNo, Kilometre, YakitTipi)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(musteri_id),
                    plaka,
                    marka,
                    model,
                    model_yili,
                    sasi_no,
                    kilometre,
                    yakit_tipi,
                ),
            )
            flash(f"'{plaka}' plakalı araç başarıyla eklendi.", "success")
            return redirect(url_for("arac.liste"))
        except pyodbc.IntegrityError:
            flash("Bu plaka veya şasi numarası sistemde zaten kayıtlı.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=False,
            )

    return render_template(
        "arac_form.html",
        arac=varsayilan_arac,
        musteriler=musteriler,
        yakit_tipleri=YAKIT_TIPLERI,
        duzenleme=False,
    )


@arac_bp.route("/<int:arac_id>/duzenle", methods=["GET", "POST"])
def duzenle(arac_id):
    arac = fetch_one(
        """
        SELECT AracID, MusteriID, Plaka, Marka, Model, ModelYili, SasiNo, Kilometre, YakitTipi
        FROM Araclar
        WHERE AracID = ?
        """,
        (arac_id,),
    )
    if not arac:
        flash("Araç kaydı bulunamadı.", "danger")
        return redirect(url_for("arac.liste"))

    musteriler = _musterileri_getir()

    if request.method == "POST":
        musteri_id = request.form.get("musteri_id", "").strip()
        plaka = request.form.get("plaka", "").strip().upper()
        marka = request.form.get("marka", "").strip()
        model = request.form.get("model", "").strip()
        model_yili_str = request.form.get("model_yili", "").strip()
        sasi_no = request.form.get("sasi_no", "").strip().upper() or None
        kilometre_str = request.form.get("kilometre", "0").strip() or "0"
        yakit_tipi = request.form.get("yakit_tipi", "").strip() or None

        form_verisi = {
            "AracID": arac_id,
            "MusteriID": int(musteri_id) if musteri_id.isdigit() else None,
            "Plaka": plaka,
            "Marka": marka,
            "Model": model,
            "ModelYili": model_yili_str,
            "SasiNo": sasi_no or "",
            "Kilometre": kilometre_str,
            "YakitTipi": yakit_tipi or "",
        }

        if not (musteri_id.isdigit() and plaka and marka and model and model_yili_str):
            flash("Müşteri, Plaka, Marka, Model ve Model Yılı alanları zorunludur.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=True,
            )

        try:
            model_yili = int(model_yili_str)
            kilometre = int(kilometre_str)
        except ValueError:
            flash("Model yılı ve kilometre sayısal olmalıdır.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=True,
            )

        if not (1950 <= model_yili <= 2030) or kilometre < 0:
            flash("Model yılı 1950–2030 aralığında ve kilometre en az 0 olmalıdır.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=True,
            )

        try:
            execute_query(
                """
                UPDATE Araclar
                SET MusteriID = ?, Plaka = ?, Marka = ?, Model = ?,
                    ModelYili = ?, SasiNo = ?, Kilometre = ?, YakitTipi = ?
                WHERE AracID = ?
                """,
                (
                    int(musteri_id),
                    plaka,
                    marka,
                    model,
                    model_yili,
                    sasi_no,
                    kilometre,
                    yakit_tipi,
                    arac_id,
                ),
            )
            flash("Araç bilgileri güncellendi.", "success")
            return redirect(url_for("arac.liste"))
        except pyodbc.IntegrityError:
            flash("Bu plaka veya şasi numarası başka bir araçta kayıtlı.", "danger")
            return render_template(
                "arac_form.html",
                arac=form_verisi,
                musteriler=musteriler,
                yakit_tipleri=YAKIT_TIPLERI,
                duzenleme=True,
            )

    return render_template(
        "arac_form.html",
        arac=arac,
        musteriler=musteriler,
        yakit_tipleri=YAKIT_TIPLERI,
        duzenleme=True,
    )


@arac_bp.route("/<int:arac_id>/sil", methods=["POST"])
def sil(arac_id):
    is_emri_sayisi = fetch_one(
        "SELECT COUNT(*) AS Sayi FROM IsEmirleri WHERE AracID = ?",
        (arac_id,),
    )["Sayi"]

    if is_emri_sayisi > 0:
        flash("Bu araca ait iş emri kaydı bulunduğu için silinemez.", "warning")
        return redirect(url_for("arac.liste"))

    try:
        execute_query("DELETE FROM Araclar WHERE AracID = ?", (arac_id,))
        flash("Araç kaydı silindi.", "success")
    except pyodbc.IntegrityError:
        flash("İlişkili kayıtlar bulunduğu için araç silinemedi.", "danger")

    return redirect(url_for("arac.liste"))