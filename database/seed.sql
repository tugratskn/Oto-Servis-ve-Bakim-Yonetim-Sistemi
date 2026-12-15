USE OtoServisDB;
GO

INSERT INTO Kullanicilar (AdSoyad, Email, SifreHash, Telefon, Rol) VALUES
('Sistem Yoneticisi', 'admin@otoservis.com', 'admin123', '05001112233', 'Admin'),
('Ahmet Danisman', 'danisman@otoservis.com', 'danisman123', '05002223344', 'Danisman'),
('Mehmet Usta', 'mehmet.usta@otoservis.com', 'usta123', '05003334455', 'Teknisyen'),
('Ali Usta', 'ali.usta@otoservis.com', 'usta123', '05004445566', 'Teknisyen'),
('Burak Yilmaz', 'burak@mail.com', 'musteri123', '05321112233', 'Musteri');
GO

INSERT INTO Musteriler (KullaniciID, AdSoyad, Telefon, Email, Adres) VALUES
(5, 'Burak Yilmaz', '05321112233', 'burak@mail.com', 'Kayseri / Kocasinan'),
(NULL, 'Zeynep Kaya', '05334445566', 'zeynep@mail.com', 'Kayseri / Melikgazi');
GO

INSERT INTO Araclar (MusteriID, Plaka, Marka, Model, ModelYili, SasiNo, Kilometre, YakitTipi) VALUES
(1, '38 ABC 123', 'Renault', 'Clio', 2018, 'VF15R040H59123456', 112500, 'Benzin'),
(2, '38 XYZ 789', 'Toyota', 'Corolla', 2021, 'NMTBZ3BE00R654321', 64000, 'Hibrit');
GO

INSERT INTO YedekParcalar (ParcaKodu, ParcaAdi, Kategori, StokAdedi, KritikStokSeviyesi, BirimFiyat) VALUES
('FLT-001', 'Yag Filtresi', 'Bakim', 25, 5, 350.00),
('FLT-002', 'Hava Filtresi', 'Bakim', 20, 5, 420.00),
('YAG-530', '5W-30 Tam Sentetik Motor Yagi (4L)', 'Yaglar', 15, 4, 1450.00),
('FRN-010', 'On Fren Balatasi Takimi', 'Fren Sistemi', 10, 3, 1800.00),
('AKU-060', '12V 60Ah Aku', 'Elektrik', 4, 5, 3200.00);
GO

INSERT INTO IsEmirleri (AracID, DanismanID, AtananTeknisyenID, GirisKilometre, MusteriSikayeti, Durum) VALUES
(1, 2, 3, 112500, 'Periyodik bakim ve on frenlerden ses geliyor.', 'Onarim'),
(2, 2, 4, 64000, 'Sabah ilk calismada gec mars aliyor.', 'Teshis');
GO

INSERT INTO ArizaTeshisleri (IsEmriID, TeknisyenID, TeshisAciklamasi, TahminiMaliyet, MusteriOnayi) VALUES
(1, 3, 'On fren balatalari bitmis, 10 bin bakimi gerekli.', 4500.00, 1),
(2, 4, 'Aku voltaji dusuk, degisim oneriliyor.', 3500.00, 0);
GO

INSERT INTO IscilikKalemleri (IsEmriID, TeknisyenID, IslemAciklamasi, SureSaat, IscilikUcreti) VALUES
(1, 3, 'Periyodik yag ve filtre bakimi', 1.50, 1200.00),
(1, 3, 'On fren balatasi degisimi', 1.00, 800.00);
GO

INSERT INTO KullanilanParcalar (IsEmriID, ParcaID, Adet, BirimFiyat) VALUES
(1, 1, 1, 350.00),
(1, 3, 1, 1450.00),
(1, 4, 1, 1800.00);
GO

INSERT INTO Faturalar (IsEmriID, FaturaNo, ParcaToplam, IscilikToplam, KdvOrani, GenelToplam, OdemeTipi, OdemeDurumu) VALUES
(1, 'FTR-2026-0001', 3600.00, 2000.00, 20.00, 6720.00, 'Kredi Karti', 'Odendi');
GO