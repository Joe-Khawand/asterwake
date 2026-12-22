using Ryujinx.Graphics.Shader.Decoders;
using Ryujinx.Graphics.Shader.IntermediateRepresentation;
using Ryujinx.Graphics.Shader.Translation;

using static Ryujinx.Graphics.Shader.Instructions.InstEmitHelper;
using static Ryujinx.Graphics.Shader.IntermediateRepresentation.OperandHelper;

namespace Ryujinx.Graphics.Shader.Instructions
{
    static partial class InstEmit
    {
        public static void Vmnmx(EmitterContext context)
        {
            InstVmnmx op = context.GetOp<InstVmnmx>();

            Operand srcA = InstEmitAluHelper.Extend(context, GetSrcReg(context, op.SrcA), op.ASelect);
            Operand srcC = GetSrcReg(context, op.SrcC);
            Operand srcB;

            if (op.BVideo)
            {
                srcB = InstEmitAluHelper.Extend(context, GetSrcReg(context, op.SrcB), op.BSelect);
            }
            else
            {
                int imm = op.Imm16;

                if ((op.BSelect & VectorSelect.S8B0) != 0)
                {
                    imm = (imm << 16) >> 16;
                }

                srcB = Const(imm);
            }

            Operand res;

            bool resSigned;

            if ((op.ASelect & VectorSelect.S8B0) != (op.BSelect & VectorSelect.S8B0))
            {
                // Signedness is different, but for max, result will always fit a U32,
                // since one of the inputs can't be negative, and the result is the one
                // with highest value. For min, it will always fit on a S32, since
                // one of the input can't be greater than INT_MAX and we want the lowest value.
                resSigned = !op.Mn;

                res = op.Mn ? context.IMaximumU32(srcA, srcB) : context.IMinimumS32(srcA, srcB);

                if ((op.ASelect & VectorSelect.S8B0) != 0)
                {
                    Operand isBGtIntMax = context.ICompareLess(srcB, Const(0));

                    res = context.ConditionalSelect(isBGtIntMax, srcB, res);
                }
                else
                {
                    Operand isAGtIntMax = context.ICompareLess(srcA, Const(0));

                    res = context.ConditionalSelect(isAGtIntMax, srcA, res);
                }
            }
            else
            {
                // Ra and Rb have the same signedness, so doesn't matter which one we test.
                resSigned = (op.ASelect & VectorSelect.S8B0) != 0;

                if (op.Mn)
                {
                    res = resSigned
                        ? context.IMaximumS32(srcA, srcB)
                        : context.IMaximumU32(srcA, srcB);
                }
                else
                {
                    res = resSigned
                        ? context.IMinimumS32(srcA, srcB)
                        : context.IMinimumU32(srcA, srcB);
                }
            }

            if (op.Sat)
            {
                if (op.DFormat && !resSigned)
                {
                    res = context.IMinimumU32(res, Const(int.MaxValue));
                }
                else if (!op.DFormat && resSigned)
                {
                    res = context.IMaximumS32(res, Const(0));
                }
            }

            switch (op.VideoOp)
            {
                case VideoOp.Acc:
                    res = context.IAdd(res, srcC);
                    break;
                case VideoOp.Max:
                    res = op.DFormat ? context.IMaximumS32(res, srcC) : context.IMaximumU32(res, srcC);
                    break;
                case VideoOp.Min:
                    res = op.DFormat ? context.IMinimumS32(res, srcC) : context.IMinimumU32(res, srcC);
                    break;
                case VideoOp.Mrg16h:
                    res = context.BitfieldInsert(srcC, res, Const(16), Const(16));
                    break;
                case VideoOp.Mrg16l:
                    res = context.BitfieldInsert(srcC, res, Const(0), Const(16));
                    break;
                case VideoOp.Mrg8b0:
                    res = context.BitfieldInsert(srcC, res, Const(0), Const(8));
                    break;
                case VideoOp.Mrg8b2:
                    res = context.BitfieldInsert(srcC, res, Const(16), Const(8));
                    break;
            }

            context.Copy(GetDest(op.Dest), res);
        }

        private static Operand VideoCompare(
            EmitterContext context, int ra, int rbOrImm, VectorSelect aSelect, VectorSelect bSelect,
            bool bRegister, IComp cmp)
        {
            var (a, b, aSigned, bSigned) = GetVideoSources(context, ra, rbOrImm, aSelect, bSelect, bRegister);

            if (aSigned == bSigned || cmp is IComp.F or IComp.T)
            {
                return GetIntComparison(context, cmp, a, b, aSigned);
            }

            // Narrow unsigned lanes and immediates fit in S32, even opposite a full-width signed operand.
            if (aSelect != VectorSelect.U32 && (!bRegister || bSelect != VectorSelect.U32))
            {
                return GetIntComparison(context, cmp, a, b, isSigned: true);
            }

            // A negative signed operand is strictly below any U32. Otherwise compare both as unsigned.
            Operand negative = context.ICompareLess(aSigned ? a : b, Const(0));
            Operand result = GetIntComparison(context, cmp, a, b, isSigned: false);
            bool whenNegative = cmp switch
            {
                IComp.Lt or IComp.Le => aSigned,
                IComp.Gt or IComp.Ge => bSigned,
                IComp.Ne => true,
                _ => false,
            };

            return whenNegative
                ? context.BitwiseOr(negative, result)
                : context.BitwiseAnd(context.BitwiseNot(negative), result);
        }

        public static void Vset(EmitterContext context)
        {
            InstVset op = context.GetOp<InstVset>();
            if (op.WriteCC)
            {
                throw new System.NotSupportedException("Video condition codes are not supported.");
            }
            if (op.VComp is IComp.F or IComp.T)
            {
                throw new System.NotSupportedException("Video comparison is unsupported on VSET.");
            }

            int imm16 = (int)((context.CurrOp.RawOpCode >> 20) & 0xffff);
            Operand test = VideoCompare(context, op.SrcA, op.BVideo ? op.SrcB : imm16,
                op.ASelect, op.BSelect, op.BVideo, op.VComp);
            Operand value = context.ConditionalSelect(test, Const(1), Const(0));
            Operand c = GetSrcReg(context, op.SrcC);
            Operand result = op.VideoOp switch
            {
                VideoOp.Min => context.IMinimumU32(value, c),
                VideoOp.Max => context.IMaximumU32(value, c),
                _ => MergeVideoResult(context, op.VideoOp, value, c),
            };

            context.Copy(GetDest(op.Dest), result);
        }

        public static void Vsetp(EmitterContext context)
        {
            InstVsetp op = context.GetOp<InstVsetp>();
            if (op.BoolOp > BoolOp.Xor)
            {
                throw new System.NotSupportedException("Video predicate operator is reserved.");
            }

            Operand p0Res = VideoCompare(context, op.SrcA, op.BVideo ? op.SrcB : op.Imm16,
                op.ASelect, op.BSelect, op.BVideo, op.VComp);
            Operand p1Res = context.BitwiseNot(p0Res);

            Operand pred = GetPredicate(context, op.SrcPred, op.SrcPredInv);

            p0Res = InstEmitAluHelper.GetPredLogicalOp(context, op.BoolOp, p0Res, pred);
            p1Res = InstEmitAluHelper.GetPredLogicalOp(context, op.BoolOp, p1Res, pred);

            context.Copy(Register(op.DestPred, RegisterType.Predicate), p0Res);
            context.Copy(Register(op.DestPredInv, RegisterType.Predicate), p1Res);
        }
    }
}
