# pylint: skip-file
# type: ignore

# Generated: DetectAction
# Exemplar: PickUpAction
# Valid: True

class DetectAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be detected
        """
        detection_method: str
        """
        The method or sensor that should be used for detection
        """
        detection_area: str
        """
        The area or region where the detection should take place
        """
        object_at_detection: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_detection = self.object_designator.data_copy()
            robot = BulletWorld.robot
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object

            # Get the pose of the object in the map frame
            oTm = object.get_pose()
            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                None, oTm
            )
            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")

            # Visualize the detection pose
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)

            # Move the robot's sensor (e.g., head or camera) to the detection pose
            MoveSensorMotion(adjusted_oTm, self.detection_method).resolve().perform()

            # Simulate detection (in real robot, would trigger perception pipeline)
            object.detected = True

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction(self.object_designator, self.detection_area)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        detection_methods: List[str],
        detection_areas: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.detection_methods: List[str] = detection_methods
        self.detection_areas: List[str] = detection_areas

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(
            obj_desig,
            self.detection_methods[0],
            self.detection_areas[0]
        )