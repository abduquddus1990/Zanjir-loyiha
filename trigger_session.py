from modules.scheduler import DailyScheduler

scheduler = DailyScheduler()
print("🚀 11:00 Sinov Seansi Ishga Tushirilmoqda...")
scheduler.publish_staggered_session("11:00")
print("🎉 11:00 Seansi Yakunlandi!")
