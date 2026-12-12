// Exact R79 same-sign 5% decision on supplied integer interval (NOT a source validator).
function decide(L,U,R){L=BigInt(L);U=BigInt(U);R=BigInt(R);if(L>U)throw Error('Lower exceeds upper');if(R===0n)return L===0n&&U===0n?'P':U<0n||L>0n?'F':'U';if(R<0n){[L,U,R]=[-U,-L,-R];}return 21n*L>=20n*R&&19n*U<=20n*R?'P':21n*U<20n*R||19n*L>20n*R?'F':'U';}
if(typeof module!=='undefined')module.exports={decide};
