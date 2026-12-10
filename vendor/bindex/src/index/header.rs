use bitcoin::{consensus::{self, Decodable}, hashes::Hash as _, BlockHash};
use crate::{index::{self, TxNum}, knots::BlockHeader};

#[derive(Debug, PartialEq, Eq, Clone)]
pub struct IndexedHeader {
    next_txnum: TxNum,
    hash: BlockHash,
    header: BlockHeader,
}
impl IndexedHeader {
    pub fn new(next_txnum: TxNum, hash: BlockHash, block_bytes: &index::BlockBytes) -> Self {
        let header = BlockHeader::consensus_decode(&mut block_bytes.header())
            .expect("invalid header bytes");
        assert_eq!(header.block_hash(), hash, "header hash mismatch");
        Self { next_txnum, hash, header }
    }
    pub fn serialize(&self) -> ([u8; 4], Vec<u8>) {
        let mut value = Vec::with_capacity(32 + self.header.size());
        value.extend_from_slice(self.hash.as_byte_array());
        value.extend_from_slice(&consensus::serialize(&self.header));
        (self.next_txnum.serialize(), value)
    }
    pub fn deserialize((key, value): (&[u8], &[u8])) -> Self {
        assert!(value.len() == 112 || value.len() == 196, "invalid header row length");
        let hash = BlockHash::from_byte_array(value[..32].try_into().unwrap());
        let header = BlockHeader::consensus_decode(&mut &value[32..]).unwrap();
        assert_eq!(header.size() + 32, value.len());
        assert_eq!(header.block_hash(), hash, "stored header hash mismatch");
        Self { next_txnum: TxNum::deserialize(key.try_into().unwrap()), hash, header }
    }
    pub fn next_txnum(&self) -> TxNum { self.next_txnum }
    pub fn hash(&self) -> BlockHash { self.hash }
    pub fn header(&self) -> &BlockHeader { &self.header }
}
