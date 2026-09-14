from modules.database import VideoDatabase
db = VideoDatabase()
yt, ig = db.get_staggered_pair()
print('--- NEXT UP ---')
print('YouTube & Telegram:', yt['title'] if yt else 'None', '| File:', yt['processed_file'] if yt else '')
print('Instagram & Facebook:', ig['title'] if ig else 'None', '| File:', ig['processed_file'] if ig else '')
