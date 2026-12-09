# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        
        Object designator describing the object that should be closed
        
        """
        arm: str
        """
        
        Arm that should be used for closing
        
        """
        def perform(self) -> None:
            @with_tree
            def inner_perform() -> None:
                MoveJointsMotion(
                    [robot_description.torso_joint], [0.0]
                ).resolve().perform()
                MoveJointsMotion(
                    robot_description.get_static_arm_chain("left", "park"), 
                    robot_description.get_static_arm_chain_values("left", "park")
                ).resolve().perform()
                MoveJointsMotion(
                    robot_description.get_static_arm_chain("right", "park"), 
                    robot_description.get_static_arm_chain_values("right", "park")
                ).resolve().perform()
            inner_perform()
        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arm)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[str], resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0])