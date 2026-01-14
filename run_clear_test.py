from data_loader import KaggleDataLoader

loader = KaggleDataLoader()
ok = loader.clear_existing_data()
print('clear_existing_data returned:', ok)