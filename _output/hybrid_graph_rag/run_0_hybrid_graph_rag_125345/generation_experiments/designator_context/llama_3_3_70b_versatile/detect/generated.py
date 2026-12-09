# pylint: skip-file
# type: ignore

# Generated: DetectAction
# Exemplar: All
# Valid: True

class DetectAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        
        Object designator describing the object that should be detected
        
        """
        arm: str
        """
        
        The arm that should be used for detection
        
        """
        grasp: str
        """
        
        The grasp that should be used. For example, 'left' or 'right'
        
        """
        target_location: Pose
        """
        
        Location at which the robot should focus its detection
        
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        
        """
        @with_tree
        def perform(self) -> None:
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot

            # Perform world state detecting motion
            WorldStateDetectingMotion(object_type=self.object_designator.type).resolve().perform()

        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            if self.target_location:
                position = Position(*self.target_location.position_as_list())
                orientation = Quaternion(*self.target_location.orientation_as_list())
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
        target_locations: List[Pose],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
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

        return self.Action(obj_desig, self.arms[0], self.grasps[0], self.target_locations[0])