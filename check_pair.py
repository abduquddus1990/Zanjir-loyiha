import sys
sys.path.append('.')
from modules.database import VideoDatabase
db = VideoDatabase()
yt_v, ig_v = db.get_staggered_pair()
print('YouTube Next:', yt_v['title'] if yt_v else None, 'File:', yt_v['processed_file'] if yt_v else None)
print('Instagram Next:', ig_v['title'] if ig_v else None, 'File:', ig_v['processed_file'] if ig_v else None)
stats = db.get_stats()
print('Stats:', stats)
