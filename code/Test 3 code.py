import pandas as pd
import numpy as np
import maplotlib.pyplot as plt
from sklearn.metrics import confusion_matrix




def main():
    people = [1,2,3,4,5]

    for person in people:

        pd1 = pd.read_csv(f"testps{person}")
        pd2 = pd.read_csv(f"testps{person}")

        print(pd1.head())
        print(pd2.head())




    return



if __name__ == "__main__":
    main()