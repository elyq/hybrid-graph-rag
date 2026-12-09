# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: All
# Valid: True

class PickUpAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up
        """
        arm: str
        """
        Arm that should be used for picking up
        """
        grasp: str
        position: float
        """
        
        Target position of the torso joint
        
        """
        @with_tree
        def perform(self) -> None:
            PickUpMotion(
                object_designator=self.object_designator,
                arm=self.arm,
                grasp=self.grasp,
            ).resolve().perform()
        def to_sql(self):
            return ORMPickUpAction(self.arm)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMPickUpAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            if hasattr(self, 'pickup_location'):
                position = Position(*self.pickup_location.position_as_list())
                orientation = Quaternion(*self.pickup_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.position = position.id
                action.orientation = orientation.id
            else:
                action.position = None
                action.orientation = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(PickUpAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], self.grasps[0], 0.0)

    def __iter__(self):
        pass