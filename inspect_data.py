import os
import pandas as pd

folder = "data/"   # wherever you extracted CSVs

for file in os.listdir(folder):

    if file.endswith(".csv"):

        path = os.path.join(folder, file)

        df = pd.read_csv(path)

        print("\n=================")
        print(file)
        print(df.columns.tolist())
        print(df.head())