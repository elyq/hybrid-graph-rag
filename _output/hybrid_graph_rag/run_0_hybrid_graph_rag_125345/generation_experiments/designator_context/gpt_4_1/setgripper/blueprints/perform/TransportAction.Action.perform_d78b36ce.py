# Node: TransportAction.Action.perform
# ID: TransportAction.Action.perform_d78b36ce
# Score: 0.7412447389088763
# Source: framework

        @with_tree
        def perform(self) -> None:
            robot_desig = BelieveObject(names=[robot_description.name])
            ParkArmsAction.Action(Arms.BOTH).perform()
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

            NavigateAction([pickup_pose.pose]).resolve().perform()
            PickUpAction.Action(self.object_designator, self.arm, "front").perform()
            ParkArmsAction.Action(Arms.BOTH).perform()
            try:
                place_loc = CostmapLocation(
                    target=self.target_location,
                    reachable_for=robot_desig.resolve(),
                    reachable_arm=self.arm,
                ).resolve()
            except StopIteration:
                raise ReachabilityFailure(
                    f"No location found from where the robot can reach the target location: {self.target_location}"
                )
            NavigateAction([place_loc.pose]).resolve().perform()
            PlaceAction.Action(
                self.object_designator, self.arm, self.target_location
            ).perform()
            ParkArmsAction.Action(Arms.BOTH).perform()