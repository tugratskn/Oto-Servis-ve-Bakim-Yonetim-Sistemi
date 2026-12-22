from datetime import datetime
import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, url_for
from db import execute_query, fetch_all, fetch_one

is_emri_bp = Blueprint("is_emri", __name__, url_prefix="/is-emirleri")

DURUMLAR = [
    ("Bekliyor", "Bekliyor", "secondary"),
    ("Teshis", "Teşhis", "info text-dark"),
    ("Onarim", "Onarım", "warning text-dark"),
    ("Teslime Hazir", "Teslime Hazır", "primary"),
    ("Teslim Edildi", "Teslim Edildi", "success"),
    ("Iptal", "İptal", "danger"),
]
GECERLI_DURUMLAR = {d[0] for d in DURUMLAR}
DURUM_MAP = {d[0]: {"etiket": d[1], "rozet": d[2]} for d in DURUMLAR}


def _araclari_getir():
    return fetch_all(
        """
        SELECT a.AracID, a.Plaka, a.Marka, a.Model, a.Kilometre, m.AdSoyad AS MusteriAdi
        FROM Araclar a
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        ORDER BY a.Plaka ASC
        """
    )


def _danismanlari_getir():
    return fetch_all(
        """
        SELECT KullaniciID, AdSoyad, Rol
        FROM Kullanicilar
        WHERE AktifMi = 1 AND Rol IN ('Danisman', 'Admin')
        ORDER BY AdSoyad ASC
        """
    )


def _teknisyenleri_getir():
    return fetch_all(
        """
        SELECT KullaniciID, AdSoyad
        FROM Kullanicilar
        WHERE AktifMi = 1 AND Rol = 'Teknisyen'
        ORDER BY AdSoyad ASC
        """
    )


def _parcalari_getir():
    return fetch_all(
        """
        SELECT ParcaID, ParcaKodu, ParcaAdi, StokAdedi, BirimFiyat
        FROM YedekParcalar
        ORDER BY ParcaAdi ASC
        """
    )


def _tarih_cozumle(deger):
    deger = (deger or "").strip()
    if not deger:
        return None
    return datetime.strptime(deger, "%Y-%m-%dT%H:%M")


def _ondalik_cozumle(deger):
    return float((deger or "").strip().replace(",", "."))


@is_emri_bp.route("/")
def liste():
    q = request.args.get("q", "").strip()
    durum = request.args.get("durum", "").strip()

    kosullar = []
    parametreler = []

    if q:
        like_q = f"%{q}%"
        kosullar.append(
            "(a.Plaka LIKE ? OR a.Marka LIKE ? OR a.Model LIKE ? OR m.AdSoyad LIKE ? OR ie.MusteriSikayeti LIKE ?)"
        )
        parametreler.extend([like_q, like_q, like_q, like_q, like_q])

    if durum in GECERLI_DURUMLAR:
        kosullar.append("ie.Durum = ?")
        parametreler.append(durum)

    where_sql = f"WHERE {' AND '.join(kosullar)}" if kosullar else ""

    is_emirleri = fetch_all(
        f"""
        SELECT
            ie.IsEmriID,
            ie.GirisTarihi,
            ie.TahminiTeslimTarihi,
            ie.GirisKilometre,
            ie.MusteriSikayeti,
            ie.Durum,
            a.Plaka,
            a.Marka,
            a.Model,
            m.AdSoyad AS MusteriAdi,
            m.Telefon AS MusteriTelefon,
            ISNULL(t.AdSoyad, 'Atanmadı') AS TeknisyenAdi,
            (SELECT COUNT(*) FROM ArizaTeshisleri WHERE IsEmriID = ie.IsEmriID) AS TeshisSayisi,
            (SELECT ISNULL(SUM(IscilikUcreti), 0) FROM IscilikKalemleri WHERE IsEmriID = ie.IsEmriID) AS ToplamIscilik
        FROM IsEmirleri ie
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        LEFT JOIN Kullanicilar t ON ie.AtananTeknisyenID = t.KullaniciID
        {where_sql}
        ORDER BY ie.IsEmriID DESC
        """,
        tuple(parametreler),
    )

    return render_template(
        "is_emirleri.html",
        is_emirleri=is_emirleri,
        q=q,
        secili_durum=durum,
        durumlar=DURUMLAR,
        durum_map=DURUM_MAP,
    )


@is_emri_bp.route("/yeni", methods=["GET", "POST"])
def ekle():
    araclar = _araclari_getir()
    danismanlar = _danismanlari_getir()
    teknisyenler = _teknisyenleri_getir()

    if request.method == "POST":
        arac_id = request.form.get("arac_id", "").strip()
        danisman_id = request.form.get("danisman_id", "").strip()
        teknisyen_id = request.form.get("teknisyen_id", "").strip()
        giris_km_str = request.form.get("giris_kilometre", "").strip()
        tahmini_teslim_str = request.form.get("tahmini_teslim", "").strip()
        sikayet = request.form.get("musteri_sikayeti", "").strip()
        durum = request.form.get("durum", "Bekliyor").strip()

        form_verisi = {
            "AracID": int(arac_id) if arac_id.isdigit() else None,
            "DanismanID": int(danisman_id) if danisman_id.isdigit() else None,
            "AtananTeknisyenID": int(teknisyen_id) if teknisyen_id.isdigit() else None,
            "GirisKilometre": giris_km_str,
            "TahminiTeslimTarihi": tahmini_teslim_str,
            "MusteriSikayeti": sikayet,
            "Durum": durum,
        }

        if not (arac_id.isdigit() and danisman_id.isdigit() and giris_km_str and sikayet):
            flash("Araç, Servis Danışmanı, Giriş Kilometresi ve Müşteri Şikayeti zorunludur.", "danger")
            return render_template(
                "is_emri_form.html",
                form_verisi=form_verisi,
                araclar=araclar,
                danismanlar=danismanlar,
                teknisyenler=teknisyenler,
                durumlar=DURUMLAR,
            )

        try:
            giris_km = int(giris_km_str)
            tahmini_teslim = _tarih_cozumle(tahmini_teslim_str)
        except ValueError:
            flash("Kilometre sayısal ve tahmini teslim tarihi geçerli formatta olmalıdır.", "danger")
            return render_template(
                "is_emri_form.html",
                form_verisi=form_verisi,
                araclar=araclar,
                danismanlar=danismanlar,
                teknisyenler=teknisyenler,
                durumlar=DURUMLAR,
            )

        if giris_km < 0:
            flash("Giriş kilometresi 0'dan küçük olamaz.", "danger")
            return render_template(
                "is_emri_form.html",
                form_verisi=form_verisi,
                araclar=araclar,
                danismanlar=danismanlar,
                teknisyenler=teknisyenler,
                durumlar=DURUMLAR,
            )

        if durum not in GECERLI_DURUMLAR:
            durum = "Bekliyor"

        atanan_teknisyen = int(teknisyen_id) if teknisyen_id.isdigit() else None

        execute_query(
            """
            INSERT INTO IsEmirleri
                (AracID, DanismanID, AtananTeknisyenID, TahminiTeslimTarihi, GirisKilometre, MusteriSikayeti, Durum)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(arac_id),
                int(danisman_id),
                atanan_teknisyen,
                tahmini_teslim,
                giris_km,
                sikayet,
                durum,
            ),
        )

        execute_query(
            "UPDATE Araclar SET Kilometre = ? WHERE AracID = ? AND Kilometre < ?",
            (giris_km, int(arac_id), giris_km),
        )

        yeni_kayit = fetch_one(
            "SELECT TOP 1 IsEmriID FROM IsEmirleri WHERE AracID = ? ORDER BY IsEmriID DESC",
            (int(arac_id),),
        )
        flash("Yeni iş emri başarıyla açıldı.", "success")
        if yeni_kayit:
            return redirect(url_for("is_emri.detay", is_emri_id=yeni_kayit["IsEmriID"]))
        return redirect(url_for("is_emri.liste"))

    return render_template(
        "is_emri_form.html",
        form_verisi=None,
        araclar=araclar,
        danismanlar=danismanlar,
        teknisyenler=teknisyenler,
        durumlar=DURUMLAR,
    )


@is_emri_bp.route("/<int:is_emri_id>")
def detay(is_emri_id):
    is_emri = fetch_one(
        """
        SELECT
            ie.IsEmriID,
            ie.AracID,
            ie.DanismanID,
            ie.AtananTeknisyenID,
            ie.GirisTarihi,
            ie.TahminiTeslimTarihi,
            ie.CikisTarihi,
            ie.GirisKilometre,
            ie.MusteriSikayeti,
            ie.Durum,
            a.Plaka,
            a.Marka,
            a.Model,
            a.ModelYili,
            a.YakitTipi,
            m.MusteriID,
            m.AdSoyad AS MusteriAdi,
            m.Telefon AS MusteriTelefon,
            d.AdSoyad AS DanismanAdi,
            ISNULL(t.AdSoyad, 'Atanmadı') AS TeknisyenAdi
        FROM IsEmirleri ie
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        INNER JOIN Kullanicilar d ON ie.DanismanID = d.KullaniciID
        LEFT JOIN Kullanicilar t ON ie.AtananTeknisyenID = t.KullaniciID
        WHERE ie.IsEmriID = ?
        """,
        (is_emri_id,),
    )
    if not is_emri:
        flash("İş emri kaydı bulunamadı.", "danger")
        return redirect(url_for("is_emri.liste"))

    teshisler = fetch_all(
        """
        SELECT
            ts.TeshisID,
            ts.TeknisyenID,
            k.AdSoyad AS TeknisyenAdi,
            ts.TeshisAciklamasi,
            ts.TahminiMaliyet,
            ts.MusteriOnayi,
            ts.TeshisTarihi
        FROM ArizaTeshisleri ts
        INNER JOIN Kullanicilar k ON ts.TeknisyenID = k.KullaniciID
        WHERE ts.IsEmriID = ?
        ORDER BY ts.TeshisTarihi DESC
        """,
        (is_emri_id,),
    )

    iscilikler = fetch_all(
        """
        SELECT
            ik.IscilikID,
            ik.TeknisyenID,
            k.AdSoyad AS TeknisyenAdi,
            ik.IslemAciklamasi,
            ik.SureSaat,
            ik.IscilikUcreti,
            ik.IslemTarihi
        FROM IscilikKalemleri ik
        INNER JOIN Kullanicilar k ON ik.TeknisyenID = k.KullaniciID
        WHERE ik.IsEmriID = ?
        ORDER BY ik.IslemTarihi DESC
        """,
        (is_emri_id,),
    )

    kullanilan_parcalar = fetch_all(
        """
        SELECT
            kp.KullanimID,
            kp.ParcaID,
            kp.Adet,
            kp.BirimFiyat,
            (kp.Adet * kp.BirimFiyat) AS SatirToplam,
            kp.EklenmeTarihi,
            yp.ParcaKodu,
            yp.ParcaAdi,
            yp.StokAdedi
        FROM KullanilanParcalar kp
        INNER JOIN YedekParcalar yp ON kp.ParcaID = yp.ParcaID
        WHERE kp.IsEmriID = ?
        ORDER BY kp.EklenmeTarihi DESC
        """,
        (is_emri_id,),
    )

    fatura = fetch_one(
        """
        SELECT FaturaID, FaturaNo, GenelToplam, OdemeDurumu
        FROM Faturalar
        WHERE IsEmriID = ?
        """,
        (is_emri_id,),
    )

    teknisyenler = _teknisyenleri_getir()
    parcalar = _parcalari_getir()
    toplam_tahmini = sum(float(t["TahminiMaliyet"]) for t in teshisler)
    toplam_iscilik = sum(float(i["IscilikUcreti"]) for i in iscilikler)
    toplam_saat = sum(float(i["SureSaat"]) for i in iscilikler)
    toplam_parca = sum(float(p["SatirToplam"]) for p in kullanilan_parcalar)
    ara_toplam = toplam_iscilik + toplam_parca

    return render_template(
        "is_emri_detay.html",
        is_emri=is_emri,
        teshisler=teshisler,
        iscilikler=iscilikler,
        kullanilan_parcalar=kullanilan_parcalar,
        fatura=fatura,
        teknisyenler=teknisyenler,
        parcalar=parcalar,
        durumlar=DURUMLAR,
        durum_map=DURUM_MAP,
        toplam_tahmini=toplam_tahmini,
        toplam_iscilik=toplam_iscilik,
        toplam_saat=toplam_saat,
        toplam_parca=toplam_parca,
        ara_toplam=ara_toplam,
    )


@is_emri_bp.route("/<int:is_emri_id>/guncelle", methods=["POST"])
def guncelle(is_emri_id):
    durum = request.form.get("durum", "").strip()
    teknisyen_id = request.form.get("teknisyen_id", "").strip()
    tahmini_teslim_str = request.form.get("tahmini_teslim", "").strip()

    if durum not in GECERLI_DURUMLAR:
        flash("Geçersiz iş emri durumu seçildi.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    try:
        tahmini_teslim = _tarih_cozumle(tahmini_teslim_str)
    except ValueError:
        flash("Tahmini teslim tarihi formatı geçersiz.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    atanan_teknisyen = int(teknisyen_id) if teknisyen_id.isdigit() else None

    if durum == "Teslim Edildi":
        execute_query(
            """
            UPDATE IsEmirleri
            SET Durum = ?, AtananTeknisyenID = ?, TahminiTeslimTarihi = ?,
                CikisTarihi = ISNULL(CikisTarihi, GETDATE())
            WHERE IsEmriID = ?
            """,
            (durum, atanan_teknisyen, tahmini_teslim, is_emri_id),
        )
    else:
        execute_query(
            """
            UPDATE IsEmirleri
            SET Durum = ?, AtananTeknisyenID = ?, TahminiTeslimTarihi = ?,
                CikisTarihi = NULL
            WHERE IsEmriID = ?
            """,
            (durum, atanan_teknisyen, tahmini_teslim, is_emri_id),
        )

    flash("İş emri durumu ve bilgileri güncellendi.", "success")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/sil", methods=["POST"])
def sil(is_emri_id):
    bagli = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM ArizaTeshisleri WHERE IsEmriID = ?) +
            (SELECT COUNT(*) FROM IscilikKalemleri WHERE IsEmriID = ?) +
            (SELECT COUNT(*) FROM KullanilanParcalar WHERE IsEmriID = ?) +
            (SELECT COUNT(*) FROM Faturalar WHERE IsEmriID = ?) AS ToplamBagli
        """,
        (is_emri_id, is_emri_id, is_emri_id, is_emri_id),
    )["ToplamBagli"]

    if bagli > 0:
        flash(
            "Bu iş emrine bağlı teşhis, işçilik, yedek parça veya fatura kaydı bulunduğu için silinemez.",
            "warning",
        )
        return redirect(url_for("is_emri.liste"))

    try:
        execute_query("DELETE FROM IsEmirleri WHERE IsEmriID = ?", (is_emri_id,))
        flash(f"#{is_emri_id} numaralı iş emri silindi.", "success")
    except pyodbc.IntegrityError:
        flash("İlişkili kayıtlar nedeniyle iş emri silinemedi.", "danger")

    return redirect(url_for("is_emri.liste"))


@is_emri_bp.route("/<int:is_emri_id>/teshis-ekle", methods=["POST"])
def teshis_ekle(is_emri_id):
    teknisyen_id = request.form.get("teknisyen_id", "").strip()
    aciklama = request.form.get("teshis_aciklamasi", "").strip()
    maliyet_str = request.form.get("tahmini_maliyet", "0").strip() or "0"
    musteri_onayi = 1 if request.form.get("musteri_onayi") == "1" else 0

    if not (teknisyen_id.isdigit() and aciklama):
        flash("Teknisyen ve teşhis açıklaması zorunludur.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    try:
        maliyet = _ondalik_cozumle(maliyet_str)
    except ValueError:
        flash("Tahmini maliyet geçerli bir sayı olmalıdır.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    if maliyet < 0:
        flash("Tahmini maliyet 0'dan küçük olamaz.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    execute_query(
        """
        INSERT INTO ArizaTeshisleri (IsEmriID, TeknisyenID, TeshisAciklamasi, TahminiMaliyet, MusteriOnayi)
        VALUES (?, ?, ?, ?, ?)
        """,
        (is_emri_id, int(teknisyen_id), aciklama, maliyet, musteri_onayi),
    )
    flash("Arıza teşhisi eklendi.", "success")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/teshis/<int:teshis_id>/onay", methods=["POST"])
def teshis_onay_degistir(is_emri_id, teshis_id):
    execute_query(
        """
        UPDATE ArizaTeshisleri
        SET MusteriOnayi = CASE WHEN MusteriOnayi = 1 THEN 0 ELSE 1 END
        WHERE TeshisID = ? AND IsEmriID = ?
        """,
        (teshis_id, is_emri_id),
    )
    flash("Teşhis müşteri onay durumu güncellendi.", "info")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/teshis/<int:teshis_id>/sil", methods=["POST"])
def teshis_sil(is_emri_id, teshis_id):
    execute_query(
        "DELETE FROM ArizaTeshisleri WHERE TeshisID = ? AND IsEmriID = ?",
        (teshis_id, is_emri_id),
    )
    flash("Arıza teşhisi silindi.", "success")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/iscilik-ekle", methods=["POST"])
def iscilik_ekle(is_emri_id):
    teknisyen_id = request.form.get("teknisyen_id", "").strip()
    aciklama = request.form.get("islem_aciklamasi", "").strip()
    sure_str = request.form.get("sure_saat", "1").strip()
    ucret_str = request.form.get("iscilik_ucreti", "").strip()

    if not (teknisyen_id.isdigit() and aciklama and sure_str and ucret_str):
        flash("İşçilik kaydı için tüm alanlar zorunludur.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    try:
        sure = _ondalik_cozumle(sure_str)
        ucret = _ondalik_cozumle(ucret_str)
    except ValueError:
        flash("Süre ve işçilik ücreti geçerli sayı olmalıdır.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    if sure <= 0 or ucret < 0:
        flash("Süre 0'dan büyük, işçilik ücreti ise en az 0 olmalıdır.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    execute_query(
        """
        INSERT INTO IscilikKalemleri (IsEmriID, TeknisyenID, IslemAciklamasi, SureSaat, IscilikUcreti)
        VALUES (?, ?, ?, ?, ?)
        """,
        (is_emri_id, int(teknisyen_id), aciklama, sure, ucret),
    )
    flash("İşçilik kalemi eklendi.", "success")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/iscilik/<int:iscilik_id>/sil", methods=["POST"])
def iscilik_sil(is_emri_id, iscilik_id):
    execute_query(
        "DELETE FROM IscilikKalemleri WHERE IscilikID = ? AND IsEmriID = ?",
        (iscilik_id, is_emri_id),
    )
    flash("İşçilik kalemi silindi.", "success")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/parca-ekle", methods=["POST"])
def parca_ekle(is_emri_id):
    parca_id = request.form.get("parca_id", "").strip()
    adet_str = request.form.get("adet", "1").strip()
    fiyat_str = request.form.get("birim_fiyat", "").strip()

    if not parca_id.isdigit():
        flash("Lütfen yedek parça seçiniz.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    parca = fetch_one(
        "SELECT ParcaID, ParcaAdi, BirimFiyat FROM YedekParcalar WHERE ParcaID = ?",
        (int(parca_id),),
    )
    if not parca:
        flash("Seçilen yedek parça bulunamadı.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    try:
        adet = int(adet_str)
        birim_fiyat = _ondalik_cozumle(fiyat_str) if fiyat_str else float(parca["BirimFiyat"])
    except ValueError:
        flash("Adet ve birim fiyat sayısal olmalıdır.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    if adet <= 0 or birim_fiyat < 0:
        flash("Adet 0'dan büyük, birim fiyat en az 0 olmalıdır.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    try:
        execute_query(
            """
            INSERT INTO KullanilanParcalar (IsEmriID, ParcaID, Adet, BirimFiyat)
            VALUES (?, ?, ?, ?)
            """,
            (is_emri_id, int(parca_id), adet, birim_fiyat),
        )
        flash(f"'{parca['ParcaAdi']}' ({adet} adet) eklendi ve stoktan otomatik düşüldü.", "success")
    except pyodbc.Error as err:
        if "Yetersiz yedek parca stogu" in str(err):
            flash("Yetersiz yedek parça stoğu! İstenen adet mevcut stoktan fazla.", "danger")
        else:
            flash("Parça eklenirken bir veritabanı hatası oluştu.", "danger")

    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@is_emri_bp.route("/<int:is_emri_id>/parca/<int:kullanim_id>/sil", methods=["POST"])
def parca_sil(is_emri_id, kullanim_id):
    execute_query(
        "DELETE FROM KullanilanParcalar WHERE KullanimID = ? AND IsEmriID = ?",
        (kullanim_id, is_emri_id),
    )
    flash("Kullanılan parça silindi ve stoğa otomatik iade edildi.", "success")
    return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))