// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AuditAnchor} from "./AuditAnchor.sol";

contract Outsider {
    function tryAnchor(AuditAnchor target) external {
        target.anchor(1, 10, keccak256("fake"));
    }
}

contract AuditAnchorTest {
    AuditAnchor anchor;

    function setUp() public {
        anchor = new AuditAnchor();
    }

    function test_StartsEmpty() public view {
        require(anchor.anchorCount() == 0, "should start empty");
    }

    function test_StoresAnAnchor() public {
        bytes32 h = keccak256("chain head");
        anchor.anchor(1, 100, h);
        require(anchor.anchorCount() == 1, "one anchor expected");
        AuditAnchor.Anchor memory a = anchor.getAnchor(0);
        require(a.firstLogId == 1 && a.lastLogId == 100, "wrong range");
        require(a.chainHash == h, "wrong hash");
    }

    function test_RequiresContiguousRanges() public {
        anchor.anchor(1, 100, keccak256("a"));
        try anchor.anchor(150, 200, keccak256("b")) {
            revert("a gap should be rejected");
        } catch {}
        anchor.anchor(101, 200, keccak256("b"));
        require(anchor.anchorCount() == 2, "two anchors expected");
    }

    function test_RejectsOutsiders() public {
        Outsider outsider = new Outsider();
        try outsider.tryAnchor(anchor) {
            revert("an outsider should be rejected");
        } catch {}
    }
}