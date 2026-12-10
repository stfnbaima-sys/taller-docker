
class Vehiculos:
    def __init__(self, marca, modelo, año, matricula):
        self.marca = marca
        self.modelo = modelo
        self.año = año
        self.matricula = matricula

    def mostrar_datos(self):
        print("Marca:", self.marca)
        print("Modelo:", self.modelo)
        print("Año:", self.año)
        print("Matrícula:", self.matricula)


    def get_marca(self):
        return self.marca

    def get_modelo(self):
        return self.modelo

    def get_año(self):
        return self.año

    def get_matricula(self):
        return self.matricula

    # SETTERS
    def set_marca(self, marca):
        self.marca = marca

    def set_modelo(self, modelo):
        self.modelo = modelo

    def set_año(self, año):
        self.año = año

# Crear un vehículo
vehiculo1 = Vehiculos("Seat", "León", 2020, "1234 ABC")

# Mostrar sus datos
vehiculo1.mostrar_datos()


