import os
import sys

base_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.scheduler import DailyScheduler

if __name__ == "__main__":
    print("🚀 [TEST SEANSI] Navbatdagi videolarni kanallarga rotatsion tarzda chiqarish boshlandi...")
    scheduler = DailyScheduler()
    scheduler.publish_rotational_video_session("Test-Seansi")
    print("✅ Sinov seansi muvaffaqiyatli yakunlandi!")
