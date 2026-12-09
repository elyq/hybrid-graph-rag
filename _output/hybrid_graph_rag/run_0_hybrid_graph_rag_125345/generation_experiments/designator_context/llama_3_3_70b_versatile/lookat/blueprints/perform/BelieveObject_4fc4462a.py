# Node: BelieveObject
# ID: BelieveObject_4fc4462a
# Score: 0.7239732749561183
# Source: framework

class BelieveObject(ObjectDesignator):
    __tablename__ = "BelieveObject"
    id = sqlalchemy.Column(sqlalchemy.types.Integer, sqlalchemy.ForeignKey("Object.id"), primary_key=True)

    __mapper_args__ = {
        "polymorphic_identity": __tablename__,
    }

    {:METHOD:BelieveObject.__init___4fc4462a}