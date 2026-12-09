class PlaceAction(ActionDesignatorDescription):
    """
    Places an object at a target location using an arm
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed.
        """
        arm: str
        """
        Arm that should be used
        """
        target_location: Pose
        """
        Target Location to which the object should be placed
        """

        @with_tree
        def perform(self) -> None:
            robot_desig = BelieveObject(names=[robot_description.name])
            pickup_loc = CostmapLocation(
                target=self.object_designator,
                reachable_for=robot_desig.resolve(),
                reachable_arm=self.arm,
            )
            # Tries to find a pick-up posotion for the robot that uses the given arm
            pickup_pose = None
            for pose in pickup_loc:
                if self.arm in pose.reachable_arms:
                    pickup_pose = pose
                    break
            if not pickup_pose:
                raise ObjectUnfetchable(
                    f"Found no pose for the robot to grasp the object: {self.object_designator} with arm: {self.arm}"
                )

            place_loc = CostmapLocation(
                target=self.target_location,
                reachable_for=robot_desig.resolve(),
                reachable_arm=self.arm,
            ).resolve()
            NavigateAction([place_loc.pose]).resolve().perform()
            MoveTCPMotion(self.target_location, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()
            robot.detach(self.object_designator.bullet_world_object)

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm, "front")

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
        arms: List[str],
        target_locations: List[Pose],
        resolver=None,
    ):
        """
        Designator representing a place plan.

        :param object_designator_description: Object designator description or a specified Object designator that should be placed
        :param arms: A List of possible arms that could be used for placing
        :param target_locations: A list of possible target locations for the object to be placed
        :param resolver: An alternative resolver that returns a performable designator for the list of possible parameter
        """
        super(PlaceAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], self.target_locations[0])