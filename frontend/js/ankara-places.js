/* Sürekli gezilebilen yerler (Seray). Tarihleri olmadığı için etkinlik tablosunda değil, burada dururlar;
 * takvimi, "Yaklaşan" filtresini ve önerileri etkilemezler. Harita sayfası (search/map.js) ayrı bir katman
 * olarak çizer, ana sayfadaki "Ankara klasikleri" kartı (home.js) bu katmana götürür.
 * Saat ve ücret değişebildiği için yazılmaz, ziyaretçi resmî sayfaya yönlendirilir.
 * Yeni yer eklerken koordinatı ve sayfayı kontrol et: node --test frontend/tests/ankara-places.test.js
 */
(function (root, factory) {
    if (typeof module === "object" && module.exports) module.exports = factory();
    else root.AnkaraPlaces = factory();
})(typeof self !== "undefined" ? self : this, function () {
    "use strict";

    return [
        {
            id: "anitkabir", name: "Anıtkabir", kind: "Anıt ve müze", district: "Çankaya",
            lat: 39.92556, lng: 32.83778, url: "https://www.anitkabir.tsk.tr/",
            text: "Atatürk'ün anıt mezarı. 1944-1953 arasında yapıldı; içinde Atatürk ve Kurtuluş Savaşı Müzesi de var.",
        },
        {
            id: "ankara-kalesi", name: "Ankara Kalesi", kind: "Tarihî yapı", district: "Altındağ",
            lat: 39.94064, lng: 32.8646, url: "https://altindag.bel.tr/tr/tarihi-merkez/ankara-kalesi",
            text: "İç ve dış surlardan oluşan kale, Ulus'a ve eski Ankara'ya yukarıdan bakıyor.",
        },
        {
            id: "anadolu-medeniyetleri", name: "Anadolu Medeniyetleri Müzesi", kind: "Müze", district: "Altındağ",
            lat: 39.93795, lng: 32.8618, url: "https://muze.gov.tr/muze-detay?SectionId=AMM01&DistId=AMM",
            text: "Kalenin eteğinde, iki Osmanlı yapısında kurulu arkeoloji müzesi.",
        },
        {
            id: "etnografya", name: "Etnografya Müzesi", kind: "Müze", district: "Altındağ",
            lat: 39.93267, lng: 32.85489, url: "https://altindag.bel.tr/tr/tarihi-merkez/etnografya-muzesi",
            text: "Müze olarak yapılan ilk Cumhuriyet binası; Anadolu'nun giysi, el işi ve günlük yaşam eşyaları.",
        },
        {
            id: "haci-bayram", name: "Hacı Bayram Veli Camii", kind: "Cami", district: "Altındağ",
            lat: 39.94417, lng: 32.85778, url: "https://altindag.bel.tr/tr/tarihi-merkez/haci-bayram-camii",
            text: "Ulus'ta, 15. yüzyıldan kalma cami. Bahçesinde Hacı Bayram Türbesi, hemen yanında Augustus Tapınağı var.",
        },
        {
            id: "hamamonu", name: "Hamamönü", kind: "Tarihî semt", district: "Altındağ",
            lat: 39.93178, lng: 32.86699, url: "https://altindag.bel.tr/tr/tarihi-merkez/hamamonu",
            text: "Restore edilmiş 19. yüzyıl Ankara evleri, taş sokaklar ve Mehmet Akif Ersoy'un evi.",
        },
        {
            id: "kocatepe", name: "Kocatepe Camii", kind: "Cami", district: "Çankaya",
            lat: 39.91667, lng: 32.86083, url: "https://www.kulturportali.gov.tr/turkiye/ankara/gezilecekyer/kocatepe-camii-1",
            text: "1967-1987 arasında yapılan, dört minareli büyük cami.",
        },
        {
            id: "atakule", name: "Atakule", kind: "Kule", district: "Çankaya",
            lat: 39.88611, lng: 32.85611, url: "https://atakule.com.tr/",
            text: "Şehrin simgelerinden biri olan kule, Çankaya'da.",
        },
        {
            id: "cermodern", name: "CerModern", kind: "Sanat merkezi", district: "Altındağ",
            lat: 39.93206, lng: 32.84883, url: "https://www.cermodern.org/",
            text: "Sergilere ve kültür etkinliklerine ev sahipliği yapan sanat merkezi.",
        },
        {
            id: "kugulu-park", name: "Kuğulu Park", kind: "Park", district: "Çankaya",
            lat: 39.90192, lng: 32.86017, url: "https://www.cankaya.bel.tr/hizmetler/kugulu-park",
            text: "Tunalı Hilmi Caddesi'nde, havuzunda kuğular ve ördekler olan park.",
        },
        {
            id: "kurtulus-savasi", name: "Kurtuluş Savaşı Müzesi", kind: "Müze", district: "Altındağ",
            lat: 39.94226, lng: 32.85383, url: "https://muze.gov.tr/muze-detay?SectionId=CUM02&DistId=MRK",
            text: "Ulus'taki ilk Meclis binası. Kurtuluş Savaşı yıllarından belge, fotoğraf ve eşyalar sergileniyor.",
        },
        {
            id: "cumhuriyet-muzesi", name: "Cumhuriyet Müzesi", kind: "Müze", district: "Altındağ",
            lat: 39.94124, lng: 32.85172, url: "https://muze.gov.tr/muze-detay?SectionId=CUM01&DistId=MRK",
            text: "1960'a kadar kullanılan ikinci Meclis binası; mimarı Vedat Tek.",
        },
        {
            id: "roma-hamami", name: "Roma Hamamı", kind: "Açık hava müzesi", district: "Altındağ",
            lat: 39.9465, lng: 32.853, url: "https://altindag.bel.tr/tr/tarihi-merkez/roma-hamami",
            text: "Roma döneminden kalan büyük hamamın kalıntıları, bugün açık hava müzesi.",
        },
        {
            id: "arslanhane", name: "Arslanhane Camii", kind: "Cami", district: "Altındağ",
            lat: 39.93667, lng: 32.86528, url: "https://altindag.bel.tr/tr/tarihi-merkez/arslanhane-camii",
            text: "13. yüzyıldan kalma ahşap direkli cami; 2023'te UNESCO Dünya Mirası Listesi'ne girdi.",
        },
        {
            id: "ulucanlar", name: "Ulucanlar Cezaevi Müzesi", kind: "Müze", district: "Altındağ",
            lat: 39.93848, lng: 32.87311, url: "https://altindag.bel.tr/tr/tarihi-merkez/ulucanlar-cezaevi",
            text: "Eski cezaevi, 2011'den beri müze ve kültür sanat merkezi.",
        },
        {
            id: "genclik-parki", name: "Gençlik Parkı", kind: "Park", district: "Altındağ",
            lat: 39.93742, lng: 32.84998, url: "https://altindag.bel.tr/tr/tarihi-merkez/genclik-parki",
            text: "1943'te açılan, Ulus'un ortasındaki büyük şehir parkı.",
        },
        {
            id: "tabiat-tarihi", name: "MTA Tabiat Tarihi Müzesi", kind: "Müze", district: "Çankaya",
            lat: 39.90231, lng: 32.79842, url: "https://www.mta.gov.tr/tabiat-tarihi-muzesi",
            text: "Fosiller, mineraller ve madencilik tarihi; içinde planetaryum da var.",
        },
    ];
});
