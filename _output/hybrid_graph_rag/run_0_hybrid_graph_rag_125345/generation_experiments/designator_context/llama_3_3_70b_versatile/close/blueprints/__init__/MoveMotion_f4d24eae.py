# Node: MoveMotion
# ID: MoveMotion_f4d24eae
# Score: 0.6999149733693409
# Source: framework

class MoveMotion(MotionDesignator):
    __tablename__ = "MoveMotion"
    id = sqlalchemy.Column(sqlalchemy.types.Integer, sqlalchemy.ForeignKey("Motion.id"), primary_key=True)
    position = sqlalchemy.Column(sqlalchemy.types.Integer, sqlalchemy.ForeignKey("Position.id"))
    orientation = sqlalchemy.Column(sqlalchemy.types.Integer, sqlalchemy.ForeignKey("Quaternion.id"))
    __mapper_args__ = {
        "polymorphic_identity": __tablename__,
    }