import datetime
import server.lib.sub_module as sm

start_date = datetime.datetime(2026, 10, 16)
end_date = datetime.datetime(2026, 11, 16)

day_diff = end_date-start_date
day_diff2 = (end_date-start_date).days

print(day_diff)
print(day_diff2)
print("-----------------------")
print(sm.getcvg(start_date, end_date, 0))
print(sm.getcvg(start_date, end_date, 1))
print(sm.getcvg(start_date, end_date, 2))
print(sm.getcvg(start_date, end_date, 3))
print(sm.getcvg(start_date, end_date, 4))
print(sm.getcvg(start_date, end_date, 5))
print(sm.getcvg(start_date, end_date, 6))