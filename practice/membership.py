import timeit

lst = list(range(1_000_000))
st = set(lst)
dc = dict.fromkeys(lst)

for name, obj in [("list", lst),("set", st),("dict", dc)]: 
	t = timeit.timeit(lambda obj=obj: 999_999 in obj, number=200) / 200
	print(f"{name:<5} {t * 1e6:10.2f} cet")