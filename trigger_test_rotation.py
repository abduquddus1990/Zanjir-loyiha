import sys
sys.path.append('.')
from modules.scheduler import DailyScheduler
scheduler = DailyScheduler()
print('Testing publish_staggered_session...')
scheduler.publish_staggered_session('TEST_SESSION')
print('Staggered session test completed!')
