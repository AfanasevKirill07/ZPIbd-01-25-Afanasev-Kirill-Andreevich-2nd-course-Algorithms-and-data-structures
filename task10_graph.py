import json


class Graph:
    def __init__(self, inputs):
        if isinstance(inputs, list):
            self.points = {}
            for i in inputs:
                if i[0] not in self.points:
                    self.points[i[0]] = []
                self.points[i[0]].append(i[1])
                if i[1] not in self.points:
                    self.points[i[1]] = []
                self.points[i[1]].append(i[0])
        elif isinstance(inputs, str):
            self.points = json.loads(inputs)

    def __getitem__(self, k):
        return self.points[k]

    def keys(self):
        return self.points.keys()

    def __repr__(self):
        return repr(self.points)


g: Graph
with open('graph.json', 'r', encoding='utf-8') as f:
    t = str(f.read())
    g = Graph(t)
    print(g)
