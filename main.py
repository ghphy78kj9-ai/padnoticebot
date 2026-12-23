import os
import time
import re
import requests
import feedparser

# 從雲端環境變數讀取設定
BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
TARGET_USER = "pad_sexy"

# 使用多個免費公開 Nitter/RSS 鏡像源輪流抓取，防止單一伺服器繁忙或被擋
RSS_SOURCES = [
    f"https://poast.org{TARGET_USER}/rss",
    f"https://privacydev.net{TARGET_USER}/rss",
    f"https://rsshub.app{TARGET_USER}"
]

last_tweet_id = None

def clean_html(raw_html):
    # 移除 HTML 標籤，保留換行同純文字
    text = re.sub(r'<br\s*/?>', '\n', raw_html)
    text = re.sub(r'<[^>]+>', '', text)
    # 移除多餘嘅 t.co 短網址
    text = re.sub(r'https://t\.co/\w+', '', text)
    return text.strip()

def extract_images(html_content):
    # 抓取貼文入面所有圖片網址
    imgs = re.findall(r'<img[^>]+src="([^">]+)"', html_content)
    clean_imgs = []
    for img in imgs:
        # 轉換成最高畫質原圖
        if "https://twimg.com" in img:
            img = re.sub(r'&name=\w+', '&name=large', img)
        clean_imgs.append(img)
    return list(dict.fromkeys(clean_imgs)) # 去除重複圖片

def send_to_telegram(text, images):
    if not images:
        # 純文字貼文
        url = f"https://telegram.org{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": text,
            "disable_web_page_preview": True
        }
        requests.post(url, json=payload)
    elif len(images) == 1:
        # 單張圖片 + 文字
        url = f"https://telegram.org{BOT_TOKEN}/sendPhoto"
        payload = {
            "chat_id": CHAT_ID,
            "photo": images[0],
            "caption": text[:1024] # Telegram 圖片說明上限 1024 字
        }
        requests.post(url, json=payload)
    else:
        # 多張圖片（2-4張）打包成相簿發送
        url = f"https://telegram.org{BOT_TOKEN}/sendMediaGroup"
        media = []
        for idx, img_url in enumerate(images[:10]):
            item = {"type": "photo", "media": img_url}
            if idx == 0:
                item["caption"] = text[:1024]
            media.append(item)
        payload = {
            "chat_id": CHAT_ID,
            "media": media
        }
        requests.post(url, json=payload)

def check_updates():
    global last_tweet_id
    for rss_url in RSS_SOURCES:
        try:
            feed = feedparser.parse(rss_url)
            if not feed.entries:
                continue
            
            # 取得最新一則貼文
            latest = feed.entries[0]
            tweet_id = latest.id
            
            # 第一次啟動時，淨係記低最新 ID，唔會將舊 Post 洗版發出
            if last_tweet_id is None:
                last_tweet_id = tweet_id
                print(f"系統啟動成功！目前最新貼文 ID: {last_tweet_id}")
                return
            
            # 發現新貼文！
            if tweet_id != last_tweet_id:
                # 檢查係咪轉發 (Retweet)，如果唔想轉發其他人嘅 Post 可以保留呢行
                if latest.title.startswith("RT by"):
                    last_tweet_id = tweet_id
                    return
                
                last_tweet_id = tweet_id
                raw_desc = latest.get("description", "") or latest.get("summary", "")
                text = clean_html(raw_desc)
                images = extract_images(raw_desc)
                
                print(f"發現新貼文！正在發送至 Telegram... (圖片數量: {len(images)})")
                send_to_telegram(text, images)
            return # 成功讀取就跳出迴圈
        except Exception as e:
            continue

if __name__ == "__main__":
    print("開始監控 @pad_sexy ...")
    while True:
        check_updates()
        time.sleep(30) # 每 30 秒檢查一次
