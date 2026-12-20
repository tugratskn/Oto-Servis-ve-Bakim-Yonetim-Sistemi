import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, url_for
from db import execute_query, fetch_all, fetch_one

musteri_bp = Blueprint("musteri", __name__, url_prefix="/musteriler")


@musteri_bp.route("/")
def liste():
    q = request.args.get("q", "").strip()

    if q:
        like_q = f"%{q}%"
        musteriler = fetch_all(
            """
            SELECT
                m.MusteriID,
                m.AdSoyad,
                m.Telefon,
                m.Email,
                m.Adres,
                m.KayitTarihi,
                COUNT(a.AracID) AS AracSayisi
            FROM Musteriler m
            LEFT JOIN Araclar a ON m.MusteriID = a.MusteriID
            WHERE m.AdSoyad LIKE ? OR m.Telefon LIKE ? OR ISNULL(m.Email, '') LIKE ?
            GROUP BY m.MusteriID, m.AdSoyad, m.Telefon, m.Email, m.Adres, m.KayitTarihi
            ORDER BY m.MusteriID DESC
            """,
            (like_q, like_q, like_q),
        )
    else:
        musteriler = fetch_all(
            """
            SELECT
                m.MusteriID,
                m.AdSoyad,
                m.Telefon,
                m.Email,
                m.Adres,
                m.KayitTarihi,
                COUNT(a.AracID) AS AracSayisi
            FROM Musteriler m
            LEFT JOIN Araclar a ON m.MusteriID = a.MusteriID
            GROUP BY m.MusteriID, m.AdSoyad, m.Telefon, m.Email, m.Adres, m.KayitTarihi
            ORDER BY m.MusteriID DESC
            """
        )

    return render_template("musteriler.html", musteriler=musteriler, q=q)


@musteri_bp.route("/yeni", methods=["GET", "POST"])
def ekle():
    if request.method == "POST":
        ad_soyad = request.form.get("ad_soyad", "").strip()
        telefon = request.form.get("telefon", "").strip()
        email = request.form.get("email", "").strip() or None
        adres = request.form.get("adres", "").strip() or None

        form_verisi = {
            "AdSoyad": ad_soyad,
            "Telefon": telefon,
            "Email": email or "",
            "Adres": adres or "",
        }

        if not ad_soyad or not telefon:
            flash("Ad Soyad ve Telefon alanları zorunludur.", "danger")
            return render_template("musteri_form.html", musteri=form_verisi, duzenleme=False)

        execute_query(
            """
            INSERT INTO Musteriler (AdSoyad, Telefon, Email, Adres)
            VALUES (?, ?, ?, ?)
            """,
            (ad_soyad, telefon, email, adres),
        )
        flash(f"'{ad_soyad}' başarıyla kaydedildi.", "success")
        return redirect(url_for("musteri.liste"))

    return render_template("musteri_form.html", musteri=None, duzenleme=False)


@musteri_bp.route("/<int:musteri_id>/duzenle", methods=["GET", "POST"])
def duzenle(musteri_id):
    musteri = fetch_one(
        "SELECT MusteriID, AdSoyad, Telefon, Email, Adres FROM Musteriler WHERE MusteriID = ?",
        (musteri_id,),
    )
    if not musteri:
        flash("Müşteri kaydı bulunamadı.", "danger")
        return redirect(url_for("musteri.liste"))

    if request.method == "POST":
        ad_soyad = request.form.get("ad_soyad", "").strip()
        telefon = request.form.get("telefon", "").strip()
        email = request.form.get("email", "").strip() or None
        adres = request.form.get("adres", "").strip() or None

        form_verisi = {
            "MusteriID": musteri_id,
            "AdSoyad": ad_soyad,
            "Telefon": telefon,
            "Email": email or "",
            "Adres": adres or "",
        }

        if not ad_soyad or not telefon:
            flash("Ad Soyad ve Telefon alanları zorunludur.", "danger")
            return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)

        execute_query(
            """
            UPDATE Musteriler
            SET AdSoyad = ?, Telefon = ?, Email = ?, Adres = ?
            WHERE MusteriID = ?
            """,
            (ad_soyad, telefon, email, adres, musteri_id),
        )
        flash("Müşteri bilgileri güncellendi.", "success")
        return redirect(url_for("musteri.liste"))

    return render_template("musteri_form.html", musteri=musteri, duzenleme=True)


@musteri_bp.route("/<int:musteri_id>/sil", methods=["POST"])
def sil(musteri_id):
    arac_sayisi = fetch_one(
        "SELECT COUNT(*) AS Sayi FROM Araclar WHERE MusteriID = ?",
        (musteri_id,),
    )["Sayi"]

    if arac_sayisi > 0:
        flash(
            "Bu müşteriye ait kayıtlı araç bulunduğu için silinemez. Önce müşterinin araçlarını silmelisiniz.",
            "warning",
        )
        return redirect(url_for("musteri.liste"))

    try:
        execute_query("DELETE FROM Musteriler WHERE MusteriID = ?", (musteri_id,))
        flash("Müşteri kaydı silindi.", "success")
    except pyodbc.IntegrityError:
        flash("İlişkili kayıtlar bulunduğu için müşteri silinemedi.", "danger")

    return redirect(url_for("musteri.liste"))