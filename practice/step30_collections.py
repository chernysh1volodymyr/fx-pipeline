from collections import Counter, defaultdict

amounts = [120, 80, 50, 200, 95]
countries = ["CZ", "UA", "CZ", "DE", "UA"]
orders = [
    {"user": "u1", "amount": 120},
    {"user": "u2", "amount": 80},
    {"user": "u1", "amount": 50},
]
keys, values = ["EUR", "CZK"], [1.08, 0.043]
day1, day2 = ["u1", "u2", "u3"], ["u2", "u3", "u4"]
d = {"EUR": 1.08, "CZK": 0.043}
extra = {"CZK": 0.044, "UAH": 0.024}
ALLOWED = {"EUR", "CZK", "UAH", "USD"}
nested = [[1, 2], [3], [4, 5]]
s = "fx-pipeline"
lst = [1, 2, 3, 4, 5, 6]

print("01", sum(amounts))
print("02", max(amounts), amounts.index(max(amounts),0))
print("03", set(sorted(countries)))
print("04", ...)
print("05", ...)
print("06", ...)
print("07", ...)
print("08", ...)
print("09", ...)
print("10", ...)
print("11", ...)
print("12", ...)
print("13", ...)
print("14", ...)
print("15", ...)
print("16", ...)
print("17", ...)
print("18", ...)
print("19", ...)
print("20", ...)