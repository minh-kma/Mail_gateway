"""Các danh sách cố định dùng cho đặc trưng F8, F9, F10, F11 (Bảng 2.6).

Lưu ý: ba danh sách SUSPICIOUS_TLDS, SHORTENERS, BRANDS do nhóm tự lập để chạy
thực nghiệm. Khi đưa vào báo cáo cần bổ sung nguồn cho từng danh sách.
Sửa danh sách thì phải huấn luyện lại (docker compose run --rm ai-train),
vì luồng huấn luyện và luồng chấm điểm phải dùng cùng một danh sách.
"""

# F8: TLD hay bị lạm dụng cho trang giả
SUSPICIOUS_TLDS = {
    "top", "xyz", "tk", "ml", "ga", "cf", "gq", "buzz", "icu", "cyou",
    "rest", "click", "link", "live", "online", "site", "website", "space",
    "fun", "monster", "sbs", "cfd", "bond", "lol", "quest", "support",
    "work", "zip", "mov", "country", "kim", "loan", "men", "date", "win",
    "bid", "review", "stream", "download", "racing", "party", "trade",
}

# F9: dịch vụ rút gọn link phổ biến
SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly",
    "rebrand.ly", "cutt.ly", "shorturl.at", "tiny.cc", "rb.gy", "bit.do",
    "s.id", "v.gd", "t.ly", "lnkd.in", "shorte.st", "adf.ly", "bl.ink",
    "qrco.de", "x.co", "clck.ru", "u.to",
}

# F10: từ khóa nhạy cảm (đúng 6 từ ở Bảng 2.6)
KEYWORDS = ("login", "verify", "secure", "account", "update", "bank")

# F11: khoảng 50 thương hiệu hay bị giả mạo (so với "tên miền chính")
BRANDS = (
    "paypal", "apple", "icloud", "microsoft", "office", "outlook", "onedrive",
    "sharepoint", "live", "google", "gmail", "youtube", "facebook",
    "instagram", "whatsapp", "messenger", "netflix", "amazon", "ebay",
    "alibaba", "aliexpress", "dhl", "fedex", "ups", "usps", "linkedin",
    "twitter", "adobe", "dropbox", "docusign", "wellsfargo", "chase",
    "bankofamerica", "citibank", "hsbc", "americanexpress", "visa",
    "mastercard", "yahoo", "steam", "binance", "coinbase", "metamask",
    "spotify", "zoom", "telegram", "tiktok", "shopee", "lazada", "zalo",
    "vietcombank", "techcombank", "vietinbank", "agribank", "mbbank",
)

# Hậu tố cấp hai thường gặp, để lấy đúng "tên miền chính" (vd vidu.com.vn -> vidu)
SECOND_LEVEL = {"com", "net", "org", "gov", "edu", "ac", "co"}
