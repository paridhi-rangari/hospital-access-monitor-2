// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// Stores fingerprints of the audit-log hash chain.
/// Anchors can be added but never changed or deleted.
contract AuditAnchor {
    struct Anchor {
        uint64 firstLogId;   // first log covered by this anchor
        uint64 lastLogId;    // last log covered by this anchor
        bytes32 chainHash;   // hash of the last log
        uint64 anchoredAt;   // block time when it was stored
    }

    address public immutable owner;
    Anchor[] private anchors;

    event Anchored(
        uint256 indexed anchorId,
        uint64 firstLogId,
        uint64 lastLogId,
        bytes32 chainHash,
        uint64 anchoredAt
    );

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "Only the owner can anchor");
        _;
    }

    function anchor(uint64 firstLogId, uint64 lastLogId, bytes32 chainHash)
        external
        onlyOwner
        returns (uint256 anchorId)
    {
        require(firstLogId <= lastLogId, "Invalid log range");
        if (anchors.length > 0) {
            require(
                firstLogId == anchors[anchors.length - 1].lastLogId + 1,
                "Range must continue the previous anchor"
            );
        }
        anchors.push(Anchor(firstLogId, lastLogId, chainHash, uint64(block.timestamp)));
        anchorId = anchors.length - 1;
        emit Anchored(anchorId, firstLogId, lastLogId, chainHash, uint64(block.timestamp));
    }

    function anchorCount() external view returns (uint256) {
        return anchors.length;
    }

    function getAnchor(uint256 anchorId) external view returns (Anchor memory) {
        require(anchorId < anchors.length, "No such anchor");
        return anchors[anchorId];
    }
}