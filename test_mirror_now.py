import sys
sys.path.append('.')
from modules.channel_mirror import ChannelMirror
cm = ChannelMirror()
print('Testing sync_new_posts(max_posts=1)...')
count = cm.sync_new_posts(max_posts=1)
print(f'Done! Synced {count} posts.')
