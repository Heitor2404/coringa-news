"""E452: stop repeated nonproductive editorial rounds without weakening evidence gates."""
class Progresso:
    def __init__(self, limite=2):
        self.limite = limite
        self.melhor = (0, 0.0)
        self.paradas = 0

    def observar(self, segundos, aberturas):
        atual = (int(aberturas > 0), round(segundos, 3))
        if atual > self.melhor:
            self.melhor = atual
            self.paradas = 0
        else:
            self.paradas += 1
        return self.paradas >= self.limite
